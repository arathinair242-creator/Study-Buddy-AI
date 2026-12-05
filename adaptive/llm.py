"""Shared AI wrapper (Step 1) with timing, token logging, retry-once, and prompt caching."""

from __future__ import annotations

import os
import time
from typing import Optional

from dotenv import load_dotenv

import config
from adaptive import db

load_dotenv()

# Simple in-memory prompt cache (Step 10: avoid paying twice for identical prompts)
_PROMPT_CACHE: dict[tuple[str, str, float], str] = {}


class LLMError(RuntimeError):
    """Raised when an LLM call fails or API key is missing."""


def clear_prompt_cache() -> None:
    _PROMPT_CACHE.clear()


def _call_provider(prompt: str, model: str, temperature: float) -> tuple[str, int, int]:
    provider = config.LLM_PROVIDER.lower()
    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
        if not api_key or api_key in ("put-your-key-here", "put-your-gemini-key-here"):
            raise LLMError("AI API key is missing. Add GEMINI_API_KEY to your .env file.")
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature),
        )
        text = (response.text or "").strip()
        usage = getattr(response, "usage_metadata", None)
        tokens_in = int(getattr(usage, "prompt_token_count", 0) or 0)
        tokens_out = int(getattr(usage, "candidates_token_count", 0) or 0)
        return text, tokens_in, tokens_out

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
        if not api_key or api_key in ("put-your-key-here", "put-your-openai-key-here"):
            raise LLMError("AI API key is missing. Add OPENAI_API_KEY to your .env file.")
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )
        text = (response.choices[0].message.content or "").strip()
        usage = response.usage
        tokens_in = int(getattr(usage, "prompt_tokens", 0) or 0)
        tokens_out = int(getattr(usage, "completion_tokens", 0) or 0)
        return text, tokens_in, tokens_out

    raise LLMError(f"Unsupported LLM_PROVIDER: {provider}")


def call_llm(
    prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.2,
    session_id: str = "",
    use_cache: bool = True,
    db_path: Optional[str] = None,
) -> str:
    """Call the AI API, measure seconds, log tokens to calls table, and retry once on failure."""
    active_model = model or config.GENERATION_MODEL
    cache_key = (prompt, active_model, float(temperature))
    if use_cache and cache_key in _PROMPT_CACHE:
        return _PROMPT_CACHE[cache_key]

    db.init_db(db_path)
    models_to_try = [active_model]
    if config.LLM_PROVIDER.lower() == "gemini":
        for m in getattr(config, "GEMINI_MODELS", []):
            if m not in models_to_try:
                models_to_try.append(m)

    last_exc: Optional[Exception] = None
    for candidate_model in models_to_try:
        for attempt in range(2):  # try once, retry once on failure
            started = time.perf_counter()
            try:
                text, tokens_in, tokens_out = _call_provider(prompt, candidate_model, temperature)
                if not text:
                    raise LLMError("AI API returned an empty response.")
                seconds = time.perf_counter() - started
                db.log_call(
                    session_id=session_id,
                    model=candidate_model,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    seconds=seconds,
                    db_path=db_path,
                )
                if use_cache:
                    _PROMPT_CACHE[cache_key] = text
                return text
            except LLMError as exc:
                last_exc = exc
                if "API key is missing" in str(exc):
                    raise
            except Exception as exc:
                last_exc = exc
                err_str = str(exc)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    break  # immediately fall back to next model
            if attempt == 0:
                time.sleep(0.5)

    raise LLMError(f"AI service is currently unavailable: {last_exc}")
