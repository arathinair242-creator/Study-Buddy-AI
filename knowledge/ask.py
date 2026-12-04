# knowledge/ask.py : retrieve chunks, ask Gemini (with retry and fallback), return answer + sources

import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

from config import GEMINI_MODELS

load_dotenv()
_client = None


def get_client():
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key or key.startswith("put-your") or key.startswith("paste-your"):
            raise RuntimeError("GEMINI_API_KEY is missing. Add your key to the .env file.")
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=45000))  # 45 s
    return _client


def _is_quota_exhausted(error):
    message = str(error).lower()
    return ("429" in message or "resource_exhausted" in message) and (
        "quota" in message or "billing" in message
    )


def generate(prompt):
    """Try each model in order; retry once when it is busy. Returns (text, error_message)."""
    last_error = "no model tried"
    for model_name in GEMINI_MODELS:
        for attempt in range(2):
            try:
                response = get_client().models.generate_content(model=model_name, contents=prompt)
                text = (response.text or "").strip()
                if text:
                    return text, None
                last_error = f"{model_name}: empty answer"
                break
            except Exception as e:
                if _is_quota_exhausted(e):
                    return None, (
                        f"{model_name}: Gemini API quota exhausted. "
                        "Check the project's quota and billing before retrying."
                    )
                last_error = f"{model_name}: {type(e).__name__}: {str(e)[:150]}"
                busy = "503" in str(e) or "429" in str(e) or "UNAVAILABLE" in str(e)
                if busy and attempt == 0:
                    time.sleep(3)        # wait a moment, then retry the same model
                    continue
                break                    # not found or other error: go to the next model
    return None, last_error


def ask(question):
    """Return {"answer": text, "sources": [{"source": file, "page": n}, ...]}"""
    from knowledge.answer import prepare, NOT_FOUND

    prompt, chunks = prepare(question)
    if prompt is None:                   # notes don't cover it: no AI call, no cost
        return {"answer": NOT_FOUND, "sources": []}

    text, error = generate(prompt)
    if text is None:
        return {"answer": f"Sorry, the AI is busy right now. Please try again in a minute. ({error})",
                "sources": []}

    seen, sources = set(), []
    for c in chunks:
        key = (c["source"], c["page"])
        if key not in seen:
            seen.add(key)
            sources.append({"source": c["source"], "page": c["page"]})
    return {"answer": text, "sources": sources}


# Test: python -m knowledge.ask "your question"
if __name__ == "__main__":
    import sys
    result = ask(" ".join(sys.argv[1:]))
    print("\nANSWER:\n" + result["answer"])
    print("\nSOURCES (pages retrieved):")
    for s in result["sources"]:
        print(f"  - {s['source']}, page {s['page']}")