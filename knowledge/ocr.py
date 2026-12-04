# knowledge/ocr.py : read handwritten notes from a photo using Gemini

import os
from google.genai import types
from knowledge.ask import generate     # reuses the retry and model fallback

MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
NO_TEXT = "NO TEXT FOUND"

OCR_PROMPT = (
    "Transcribe the handwritten text in this image exactly as written.\n"
    "Rules:\n"
    "- Keep headings, bullet points, numbering and the order of lines.\n"
    "- Do not fix spelling or grammar, and do not add explanations or comments.\n"
    "- If a word cannot be read, write [unclear] in its place.\n"
    f"- If the image has no readable writing, reply exactly: {NO_TEXT}"
)


def read_handwriting(path):
    """Return {"text": "...", "error": None} or {"text": "", "error": "why it failed"}."""
    ext = os.path.splitext(path)[1].lower()
    if not os.path.exists(path):
        return {"text": "", "error": f"File not found: {path}"}
    if ext not in MIME:
        return {"text": "", "error": f"Unsupported image type {ext}. Use jpg, png or webp."}

    with open(path, "rb") as f:
        image_part = types.Part.from_bytes(data=f.read(), mime_type=MIME[ext])

    text, error = generate([image_part, OCR_PROMPT])
    if text is None:
        return {"text": "", "error": f"The AI could not read the image: {error}"}
    if text.strip() == NO_TEXT:
        return {"text": "", "error": "No readable handwriting found in this image."}
    return {"text": text.strip(), "error": None}


# Test: python -m knowledge.ocr data/samples/hand_page1.jpeg
if __name__ == "__main__":
    import sys
    result = read_handwriting(sys.argv[1])
    if result["error"]:
        print("PROBLEM:", result["error"])
    else:
        print(result["text"])
        print(f"\n--- {len(result['text'].split())} words read ---")