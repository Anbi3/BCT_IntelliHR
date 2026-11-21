import io
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from src.member_b_rag import (
    INSUFFICIENT_EVIDENCE,
    validate_screenshot,
    answer_question,
)


def png_bytes(width: int = 20, height: int = 20) -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(stream, format="PNG")
    return stream.getvalue()


class ScreenshotAndRagTests(unittest.TestCase):
    def test_screenshot_validation_accepts_valid_png(self):
        mime_type = validate_screenshot(png_bytes())
        self.assertEqual(mime_type, "image/png")

    def test_screenshot_validation_rejects_empty_input(self):
        with self.assertRaises(ValueError):
            validate_screenshot(b"")

    def test_screenshot_validation_rejects_invalid_bytes(self):
        with self.assertRaises(ValueError):
            validate_screenshot(b"not an image")

    def test_answer_requires_consent_before_sending_screenshot(self):
        with self.assertRaisesRegex(ValueError, "requires consent"):
            answer_question(
                "How do I submit a timecard?",
                screenshot_bytes=png_bytes(),
                allow_external_screenshot=False,
                log=False,
            )

    @patch("src.member_b_rag._api_key", return_value="")
    @patch("src.member_b_rag.search_chunks", return_value=[])
    @patch("src.member_b_rag.get_collection")
    def test_answer_returns_insufficient_evidence_without_api_key(
        self,
        get_collection,
        search_chunks,
        api_key,
    ):
        fake_collection = Mock()
        fake_collection.count.return_value = 1
        fake_collection.get.return_value = {"ids": ["existing-member-b-chunk"]}
        get_collection.return_value = fake_collection

        result = answer_question(
            "What is the pet insurance policy?",
            log=False,
        )

        self.assertFalse(result["evidence_sufficient"])
        self.assertEqual(result["answer"], INSUFFICIENT_EVIDENCE)


if __name__ == "__main__":
    unittest.main()
