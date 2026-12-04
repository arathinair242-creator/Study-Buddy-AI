# knowledge/ocr.py : read handwritten notes from a photo using Gemini (with image cleaning + Tesseract backup)

import io
import os
import numpy as np
from PIL import Image, ImageEnhance, ImageOps, UnidentifiedImageError
from google.genai import types
from knowledge.ask import generate     # reuses the retry and model fallback

MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
NO_TEXT = "NO TEXT FOUND"
MAX_IMAGE_MB = 20
MIN_IMAGE_DIM = 50
MIN_BLUR_VARIANCE = 25.0

OCR_PROMPT = (
    "Transcribe the handwritten text in this image exactly as written.\n"
    "Rules:\n"
    "- Keep headings, bullet points, numbering and the order of lines.\n"
    "- Do not fix spelling or grammar, and do not add explanations or comments.\n"
    "- If a word cannot be read, write [unclear] in its place.\n"
    f"- If the image has no readable writing, reply exactly: {NO_TEXT}"
)


def measure_sharpness(image):
    """Return Laplacian variance of a grayscale image (higher = sharper)."""
    preview = ImageOps.grayscale(image)
    preview.thumbnail((1200, 1200))
    arr = np.asarray(preview, dtype=np.float64)
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return 0.0
    lap = (
        arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:]
        - 4.0 * arr[1:-1, 1:-1]
    )
    return float(lap.var())


def clean_image(image):
    """Rotate upright (EXIF), convert to grayscale, boost contrast and sharpness."""
    oriented = ImageOps.exif_transpose(image)
    gray = ImageOps.grayscale(oriented)
    contrasted = ImageOps.autocontrast(gray, cutoff=1)
    contrasted = ImageEnhance.Contrast(contrasted).enhance(1.35)
    return ImageEnhance.Sharpness(contrasted).enhance(1.3)


def _to_png_bytes(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _tesseract_ocr(image):
    """Backup OCR using Tesseract if pytesseract and the Tesseract binary are available."""
    try:
        import pytesseract
    except ImportError:
        return None, "Tesseract backup is not installed"

    cmd = os.getenv("TESSERACT_CMD", "").strip()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd

    try:
        text = pytesseract.image_to_string(image).strip()
    except Exception as e:
        return None, f"Tesseract backup failed ({type(e).__name__})"

    if not text:
        return None, "Tesseract backup found no readable text"
    return text, None


def _validate_image(path):
    """Validate image file and check for empty, oversized, corrupt, or blurry photos."""
    ext = os.path.splitext(path)[1].lower()
    if not os.path.exists(path):
        return None, f"File not found: {path}"
    if ext not in MIME:
        return None, f"Unsupported image type {ext}. Use jpg, png or webp."
    size = os.path.getsize(path)
    if size == 0:
        return None, "This image file is empty. Please upload a valid photo."
    if size > MAX_IMAGE_MB * 1024 * 1024:
        return None, f"This image is larger than {MAX_IMAGE_MB} MB. Please upload a smaller one."

    try:
        with Image.open(path) as opened:
            opened.load()
            image = ImageOps.exif_transpose(opened).copy()
    except (UnidentifiedImageError, OSError):
        return None, "Could not open this image. It may be damaged or not a valid photo."

    w, h = image.size
    if w < MIN_IMAGE_DIM or h < MIN_IMAGE_DIM:
        return None, "This image is too small to read handwriting clearly. Please upload a clearer photo."

    if measure_sharpness(image) < MIN_BLUR_VARIANCE:
        return None, (
            "This photo looks too blurry to read clearly. "
            "Please retake it in good lighting and hold the camera steady."
        )
    return image, None


def read_handwriting(path):
    """Return {"text": "...", "error": None} or {"text": "", "error": "why it failed"}."""
    image, validation_error = _validate_image(path)
    if validation_error:
        return {"text": "", "error": validation_error}

    raw_part = types.Part.from_bytes(data=_to_png_bytes(image), mime_type="image/png")

    text, error = generate([raw_part, OCR_PROMPT])

    # If the raw image failed (non-quota) or gave no text, clean contrast/sharpness and retry
    quota_hit = bool(error and "quota exhausted" in error.lower())
    cleaned = clean_image(image)
    if not quota_hit and (text is None or text.strip() == NO_TEXT):
        cleaned_part = types.Part.from_bytes(data=_to_png_bytes(cleaned), mime_type="image/png")
        retry_text, retry_error = generate([cleaned_part, OCR_PROMPT])
        if retry_text is not None and retry_text.strip() != NO_TEXT:
            return {"text": retry_text.strip(), "error": None}
        if retry_error:
            error = retry_error
            quota_hit = "quota exhausted" in error.lower()
        text = retry_text

    # If Gemini failed or found no text, try Tesseract as a local backup
    if text is None or text.strip() == NO_TEXT:
        tess_text, _ = _tesseract_ocr(cleaned)
        if tess_text:
            return {"text": tess_text, "error": None}
        if text is not None and text.strip() == NO_TEXT:
            return {"text": "", "error": "No readable handwriting found in this image."}
        return {"text": "", "error": f"The AI could not read the image: {error}"}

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