import unittest
from unittest.mock import patch

from knowledge.concepts import QuotaExhaustedError, TaggingError, _parse_json, tag_chunk


class ParseJsonTests(unittest.TestCase):
    def test_parses_json_with_prose_and_markdown_fence(self):
        result = _parse_json(
            'Here is the result:\n```json\n'
            '{"concepts": ["gradient descent"], "prerequisites": {}}\n```'
        )

        self.assertEqual(result, {"concepts": ["gradient descent"], "prerequisites": {}})

    def test_returns_none_for_invalid_json(self):
        self.assertIsNone(_parse_json("I could not produce a JSON response."))


class TagChunkTests(unittest.TestCase):
    def test_surfaces_ai_request_error(self):
        with patch(
            "knowledge.concepts.generate",
            return_value=(None, "503 Service Unavailable"),
        ):
            with self.assertRaisesRegex(TaggingError, "503 Service Unavailable"):
                tag_chunk("A note about gradient descent.")

    def test_identifies_quota_error_for_batch_stop(self):
        with patch(
            "knowledge.concepts.generate",
            return_value=(None, "Gemini API quota exhausted. Check billing."),
        ):
            with self.assertRaises(QuotaExhaustedError):
                tag_chunk("A note about gradient descent.")

    def test_parses_and_normalizes_model_response(self):
        with patch(
            "knowledge.concepts.generate",
            return_value=(
                'Result:\n{"concepts": ["Gradient Descent"], '
                '"prerequisites": {"gradient descent": ["Derivatives"]}}',
                None,
            ),
        ):
            concepts, prerequisites = tag_chunk("A note about gradient descent.")

        self.assertEqual(concepts, ["gradient descent"])
        self.assertEqual(prerequisites, {"gradient descent": ["derivatives"]})


if __name__ == "__main__":
    unittest.main()
