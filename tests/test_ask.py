import unittest
from types import SimpleNamespace
from unittest.mock import patch

from knowledge.ask import generate


class FakeModels:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        self.request = kwargs
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class GenerateTests(unittest.TestCase):
    def test_quota_error_stops_without_fallback_attempts(self):
        models = FakeModels([
            Exception("429 RESOURCE_EXHAUSTED: exceeded current quota; check billing"),
        ])
        client = SimpleNamespace(models=models)

        with (
            patch("knowledge.ask.GEMINI_MODELS", ["gemini-test", "gemini-fallback"]),
            patch("knowledge.ask.get_client", return_value=client),
        ):
            text, error = generate("test prompt")

        self.assertIsNone(text)
        self.assertIn("quota exhausted", error)
        self.assertEqual(models.calls, 1)

    def test_temporary_503_retries_same_model_once(self):
        models = FakeModels([
            Exception("503 UNAVAILABLE"),
            SimpleNamespace(text="tagged"),
        ])
        client = SimpleNamespace(models=models)

        with (
            patch("knowledge.ask.GEMINI_MODELS", ["gemini-test"]),
            patch("knowledge.ask.get_client", return_value=client),
            patch("knowledge.ask.time.sleep"),
        ):
            text, error = generate("test prompt")

        self.assertEqual(text, "tagged")
        self.assertIsNone(error)
        self.assertEqual(models.calls, 2)


if __name__ == "__main__":
    unittest.main()
