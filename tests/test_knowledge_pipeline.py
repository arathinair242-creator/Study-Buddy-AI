import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chromadb
import pymupdf
from PIL import Image, ImageFilter

from knowledge import concepts, ingest, ocr, parse, retrieve, store


class BadInputTests(unittest.TestCase):
    def test_ingest_missing_file_returns_friendly_error(self):
        res = ingest.ingest("data/samples/does_not_exist.pdf")
        self.assertEqual(res["chunks_saved"], 0)
        self.assertIn("File not found", res["error"])

    def test_ingest_unsupported_extension(self):
        res = ingest.ingest("README.md")
        self.assertEqual(res["chunks_saved"], 0)
        self.assertIn("Unsupported file type", res["error"])

    def test_ingest_oversized_file(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            with patch("knowledge.ingest.os.path.getsize", return_value=25 * 1024 * 1024):
                res = ingest.ingest(tmp_path)
            self.assertEqual(res["chunks_saved"], 0)
            self.assertIn("larger than", res["error"])
        finally:
            os.remove(tmp_path)

    def test_ingest_empty_zero_byte_pdf(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            res = ingest.ingest(tmp_path)
            self.assertEqual(res["chunks_saved"], 0)
            self.assertIn("empty", res["error"].lower())
        finally:
            os.remove(tmp_path)

    def test_ingest_blank_page_pdf(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            doc = pymupdf.open()
            doc.new_page()
            doc.save(tmp_path)
            doc.close()

            res = ingest.ingest(tmp_path)
            self.assertEqual(res["chunks_saved"], 0)
            self.assertIn("No text found", res["error"])
        finally:
            os.remove(tmp_path)

    def test_ingest_corrupt_pdf(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"not actually a pdf file")
            tmp_path = tmp.name
        try:
            res = ingest.ingest(tmp_path)
            self.assertEqual(res["chunks_saved"], 0)
            self.assertIn("Could not read this file", res["error"])
        finally:
            os.remove(tmp_path)


class OcrPipelineTests(unittest.TestCase):
    def test_real_sample_photos_pass_validation(self):
        for name in ("hand_page1.jpeg", "hand_page2.jpeg", "hand_page3.jpeg"):
            path = Path("data/samples") / name
            img, err = ocr._validate_image(str(path))
            self.assertIsNone(err, f"{name} failed validation unexpectedly: {err}")
            self.assertIsNotNone(img)

    def test_blurry_photo_is_rejected_with_friendly_message(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            with Image.open("data/samples/hand_page1.jpeg") as im:
                blurred = im.filter(ImageFilter.GaussianBlur(radius=6))
                blurred.save(tmp_path)

            res = ocr.read_handwriting(tmp_path)
            self.assertEqual(res["text"], "")
            self.assertIn("blurry", res["error"].lower())
        finally:
            os.remove(tmp_path)

    def test_corrupt_image_returns_friendly_error(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp.write(b"corrupt image bytes")
            tmp_path = tmp.name
        try:
            res = ocr.read_handwriting(tmp_path)
            self.assertEqual(res["text"], "")
            self.assertIn("Could not open this image", res["error"])
        finally:
            os.remove(tmp_path)

    def test_empty_zero_byte_image_returns_friendly_error(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            res = ocr.read_handwriting(tmp_path)
            self.assertEqual(res["text"], "")
            self.assertIn("empty", res["error"].lower())
        finally:
            os.remove(tmp_path)

    def test_retries_with_cleaned_image_when_raw_returns_no_text(self):
        with patch(
            "knowledge.ocr.generate",
            side_effect=[(ocr.NO_TEXT, None), ("Cleaned transcription text", None)],
        ) as mock_gen:
            res = ocr.read_handwriting("data/samples/hand_page1.jpeg")

        self.assertIsNone(res["error"])
        self.assertEqual(res["text"], "Cleaned transcription text")
        self.assertEqual(mock_gen.call_count, 2)

    def test_falls_back_to_tesseract_when_ai_quota_exhausted(self):
        with (
            patch(
                "knowledge.ocr.generate",
                return_value=(None, "gemini: Gemini API quota exhausted."),
            ) as mock_gen,
            patch(
                "knowledge.ocr._tesseract_ocr",
                return_value=("Tesseract backup transcript", None),
            ) as mock_tess,
        ):
            res = ocr.read_handwriting("data/samples/hand_page1.jpeg")

        self.assertIsNone(res["error"])
        self.assertEqual(res["text"], "Tesseract backup transcript")
        self.assertEqual(mock_gen.call_count, 1)
        self.assertEqual(mock_tess.call_count, 1)


class PptxAndChromaIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.client = chromadb.EphemeralClient()
        self.collection_name = f"test_{self._testMethodName}"
        self.test_collection = self.client.get_or_create_collection(self.collection_name)
        self.patches = [
            patch.object(store, "collection", self.test_collection),
            patch.object(retrieve, "collection", self.test_collection),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass
        self.tmpdir.cleanup()

    def _make_pdf(self, path, page_texts):
        doc = pymupdf.open()
        for txt in page_texts:
            page = doc.new_page()
            page.insert_textbox(pymupdf.Rect(50, 50, 540, 750), txt)
        doc.save(path)
        doc.close()

    def test_read_pptx_sample_slides(self):
        slides = parse.read_pptx("data/samples/test_slides.pptx")
        self.assertEqual(len(slides), 12)
        self.assertEqual(slides[0]["page"], 1)

    def test_file_replacement_deletes_stale_chunks(self):
        pdf_path = os.path.join(self.tmpdir.name, "study_notes.pdf")

        # Version 1: 2 pages about photosynthesis and chlorophyll
        v1_p1 = "Photosynthesis converts sunlight into chemical energy inside plant chloroplasts. " * 6
        v1_p2 = "Chlorophyll absorbs red and blue wavelengths of light during photosynthesis. " * 6
        self._make_pdf(pdf_path, [v1_p1, v1_p2])

        res1 = ingest.ingest(pdf_path)
        self.assertIsNone(res1["error"])
        self.assertEqual(res1["chunks_saved"], 2)
        self.assertEqual(self.test_collection.count(), 2)

        # Version 2: 1 page completely replacing content with cellular respiration
        v2_p1 = "Cellular respiration breaks down glucose inside mitochondria to produce ATP energy. " * 6
        self._make_pdf(pdf_path, [v2_p1])

        res2 = ingest.ingest(pdf_path)
        self.assertIsNone(res2["error"])
        self.assertEqual(res2["chunks_saved"], 1)
        self.assertEqual(self.test_collection.count(), 1)

        hits = retrieve.retrieve("mitochondria ATP", k=4)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["source"], "study_notes.pdf")
        self.assertIn("Cellular respiration", hits[0]["text"])
        self.assertNotIn("Chlorophyll", hits[0]["text"])

    def test_reviewed_handwriting_replacement_and_concept_filter(self):
        n1 = ingest.save_reviewed_text(
            "Gradient descent updates parameters iteratively using the derivative of the loss function. " * 4,
            "notes_gd.jpeg",
        )
        self.assertEqual(n1, 1)

        # Tag stored chunk manually to test concept-filtered retrieve()
        store.save_chunks([
            {
                "chunk_id": "notes_gd.jpeg_p1_c0",
                "text": "Gradient descent updates parameters iteratively using the derivative of the loss function. " * 4,
                "source": "notes_gd.jpeg",
                "page": 1,
                "upload_type": "handwritten",
                "concepts": ["gradient descent"],
                "prerequisites": ["derivatives", "loss function"],
            },
            {
                "chunk_id": "other.pdf_p1_c0",
                "text": "Linear regression fits a line by minimizing squared residuals across data points. " * 4,
                "source": "other.pdf",
                "page": 1,
                "upload_type": "typed",
                "concepts": ["linear regression"],
                "prerequisites": ["algebra"],
            },
        ])

        filtered = retrieve.retrieve("how do models learn?", concept="Gradient  Descent", k=2)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["source"], "notes_gd.jpeg")
        self.assertEqual(filtered[0]["prerequisites"], ["derivatives", "loss function"])


class PrereqLookupTests(unittest.TestCase):
    def test_get_prereqs_normalizes_case_and_spaces(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            prereq_file = Path(tmpdir) / "prereqs.json"
            with patch.object(concepts, "PREREQ_FILE", prereq_file):
                concepts.save_prereqs({"gradient descent": ["derivatives", "loss function"]})
                self.assertEqual(
                    concepts.get_prereqs("  Gradient   Descent "),
                    ["derivatives", "loss function"],
                )
                self.assertEqual(concepts.get_prereqs("unknown topic"), [])


if __name__ == "__main__":
    unittest.main()
