# knowledge/ingest.py : handwritten photo -> text file to review -> chunks in the library

import os
import sys

from knowledge.ocr import read_handwriting
from knowledge.chunk import make_chunks

OCR_DIR = "data/ocr"


def ocr_to_file(image_path):
    """Read a photo and save the text to a .txt file the student can correct."""
    result = read_handwriting(image_path)
    if result["error"]:
        return None, result["error"]
    os.makedirs(OCR_DIR, exist_ok=True)
    name = os.path.splitext(os.path.basename(image_path))[0]
    txt_path = os.path.join(OCR_DIR, name + ".txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(result["text"])
    return txt_path, None


def clean(text):
    """Remove table lines like | :--- | :--- | and turn table bars into spaces."""
    lines = [ln for ln in text.splitlines() if not set(ln.strip()) <= set("|:- ")]
    return "\n".join(lines).replace("|", " ")


def ingest_text_file(txt_path, source_name):
    """Chunk the (corrected) text and save it in the library. Returns the number of chunks."""
    from knowledge.store import save_chunks

    with open(txt_path, encoding="utf-8") as f:
        text = clean(f.read()).strip()
    if not text:
        return 0
    chunks = make_chunks([{"text": text, "page": 1}], source_name, upload_type="handwritten")
    return save_chunks(chunks)

def extract_handwriting_text(image_path):
    """Read a photo and return the text WITHOUT saving anything.
    Arathi shows this in an editable box. Returns {"text": "...", "error": None or message}."""
    return read_handwriting(image_path)


def save_reviewed_text(text, source_name):
    """Save the student's corrected text into the library. Returns the number of chunks saved.
    Same pipeline as a PDF: clean -> chunks -> embeddings -> Chroma."""
    from knowledge.store import save_chunks, delete_source

    text = clean(text or "").strip()
    if not text:
        return 0

    # If this source was saved before, remove the old chunks first,
    # so a shorter corrected text does not leave stale chunks behind.
    delete_source(source_name)

    chunks = make_chunks([{"text": text, "page": 1}], source_name, upload_type="handwritten")
    return save_chunks(chunks)

MAX_FILE_MB = 20
PDF_EXT = {".pdf"}
SLIDE_EXT = {".pptx"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def ingest(file_path):
    """One call for any upload. Returns {"chunks_saved": n, "source": name, "error": None or message}.
    PDF and slides are saved directly. Photos are only read here; use
    extract_handwriting_text + save_reviewed_text if the student should review the text first."""
    from knowledge.parse import read_pdf, read_pptx
    from knowledge.store import save_chunks, delete_source

    source = os.path.basename(file_path)
    ext = os.path.splitext(file_path)[1].lower()

    def fail(message):
        return {"chunks_saved": 0, "source": source, "error": message}

    if not os.path.exists(file_path):
        return fail(f"File not found: {file_path}")
    size = os.path.getsize(file_path)
    if size == 0:
        return fail("This file is empty. Please upload a file with content.")
    if size > MAX_FILE_MB * 1024 * 1024:
        return fail(f"This file is larger than {MAX_FILE_MB} MB. Please upload a smaller one.")

    try:
        if ext in PDF_EXT:
            pages, upload_type = read_pdf(file_path), "typed"
            if not pages:
                return fail("No text found in this PDF. It may be a scanned file. "
                            "Try uploading photos of the pages instead.")
        elif ext in SLIDE_EXT:
            pages, upload_type = read_pptx(file_path), "typed"
            if not pages:
                return fail("No text found in these slides.")
        elif ext in IMAGE_EXT:
            result = read_handwriting(file_path)
            if result["error"]:
                return fail(result["error"])
            pages, upload_type = [{"text": clean(result["text"]), "page": 1}], "handwritten"
        else:
            return fail(f"Unsupported file type '{ext}'. Use PDF, PPTX, JPG, PNG or WEBP.")
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        return fail(f"Could not read this file ({type(e).__name__}). It may be damaged.")

    delete_source(source)                            # replace old version, no stale chunks
    chunks = make_chunks(pages, source, upload_type=upload_type)
    return {"chunks_saved": save_chunks(chunks), "source": source, "error": None}


# Step A: python -m knowledge.ingest ocr data/samples/hand_page1.jpeg
# Step B: review and correct the text
# Step C: run the printed save command


def show_save_command(txt_path, source_name):
    print("After reviewing/correcting the text, save it with:")
    print(f'python -m knowledge.ingest save "{txt_path}" "{source_name}"')


if __name__ == "__main__":
    if sys.argv[1:2] == ["ocr"] and len(sys.argv) in (3, 4):
        image_path = sys.argv[2]
        overwrite = len(sys.argv) == 4 and sys.argv[3] == "--overwrite"
        if len(sys.argv) == 4 and not overwrite:
            print("Usage:\n  python -m knowledge.ingest ocr <image> [--overwrite]")
            sys.exit(2)

        name = os.path.splitext(os.path.basename(image_path))[0]
        txt_path = os.path.join(OCR_DIR, name + ".txt")
        source_name = os.path.basename(image_path)
        if os.path.exists(txt_path) and not overwrite:
            print(f"Transcript already exists; left unchanged: {txt_path}")
            show_save_command(txt_path, source_name)
        else:
            path, error = ocr_to_file(image_path)
            print("PROBLEM:" if error else "Text saved to:", error or path)
            if path:
                show_save_command(path, source_name)
    elif len(sys.argv) >= 4 and sys.argv[1] == "save":
        n = ingest_text_file(sys.argv[2], sys.argv[3])
        from knowledge.store import collection

        print(f"Saved {n} chunks from {sys.argv[3]}. Library now has {collection.count()} chunks.")
    else:
        print(
            "Usage:\n"
            "  python -m knowledge.ingest ocr <image> [--overwrite]\n"
            "  python -m knowledge.ingest save <txt file> <source name>"
        )