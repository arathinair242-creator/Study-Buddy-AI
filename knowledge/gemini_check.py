# knowledge/gemini_check.py : try several Gemini models and show which ones answer

import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"),
                      http_options=types.HttpOptions(timeout=30000))   # 30 seconds

MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash", "gemini-3-flash-preview"]

for name in MODELS:
    start = time.time()
    try:
        r = client.models.generate_content(model=name, contents="Reply with the single word: ready")
        print(f"OK     {name}  ({time.time() - start:.1f}s)  -> {r.text.strip()}")
    except Exception as e:
        print(f"FAILED {name}  -> {type(e).__name__}: {str(e)[:120]}")