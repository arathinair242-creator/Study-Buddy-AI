# knowledge/parse.py : read text out of files, page by page

import os
import pymupdf  # PDF reader (the library we installed as "pymupdf")


def read_pdf(path):
    """Open a PDF and return a list of pages: [{"text": "...", "page": 1}, ...]"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    if os.path.getsize(path) == 0:
        raise ValueError("This PDF file is empty.")

    pages = []
    doc = pymupdf.open(path)
    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise ValueError("This PDF is password-protected. Please upload an unlocked copy.")
        for number, page in enumerate(doc, start=1):   # page numbers start at 1
            text = page.get_text().strip()
            if text:                                   # skip pages with no text
                pages.append({"text": text, "page": number})
    finally:
        doc.close()
    return pages

def read_pptx(path):
    """Open a PowerPoint file and return one entry per slide: [{"text": "...", "page": 1}, ...]
    The slide number is used as the page number."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    if os.path.getsize(path) == 0:
        raise ValueError("This PowerPoint file is empty.")

    from pptx import Presentation

    prs = Presentation(path)
    pages = []
    for number, slide in enumerate(prs.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    parts.append(" ".join(cell.text for cell in row.cells))
        if slide.has_notes_slide:
            parts.append(slide.notes_slide.notes_text_frame.text)
        text = "\n".join(p.strip() for p in parts if p and p.strip())
        if text:
            pages.append({"text": text, "page": number})
    return pages


# This block only runs when you start the file directly, so we can test it.


if __name__ == "__main__":
    import sys
    path = sys.argv[1]
    result = read_pdf(path)
    print(f"Pages with text: {len(result)}")
    print("--- First 300 characters of the first page ---")
    print(result[0]["text"][:300])