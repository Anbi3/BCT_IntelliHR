import unittest
from email.message import EmailMessage

from src.member_b_documents import html_to_text, parse_eml, sanitize_image_text


class EmailExtractionTests(unittest.TestCase):
    def test_multipart_email_indexes_one_plain_text_body(self):
        message = EmailMessage()
        message["Subject"] = "5-Day Work Week Policy"
        message.set_content("Effective 15 July 2026. Eligible employees include G5 and above.")
        message.add_alternative(
            "<html><body><p>Effective 15 July 2026.</p>"
            "<p>Eligible employees include G5 and above.</p></body></html>",
            subtype="html",
        )

        blocks = parse_eml(message.as_bytes(), "policy.eml")

        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].content_type, "email_body")
        self.assertIn("G5 and above", blocks[0].text)
        self.assertEqual(blocks[0].text.count("Effective 15 July 2026"), 1)

    def test_html_only_email_produces_readable_text(self):
        message = EmailMessage()
        message["Subject"] = "HR update"
        message.set_content(
            "<html><body><p>Payroll cutoff is the 21st.</p></body></html>",
            subtype="html",
        )

        blocks = parse_eml(message.as_bytes(), "policy.eml")

        self.assertIn("Payroll cutoff is the 21st.", blocks[0].text)

    def test_html_script_content_is_not_extracted(self):
        text = html_to_text("<p>Policy update</p><script>secret()</script>")
        self.assertEqual(text, "Policy update")

    def test_image_text_with_identity_fields_is_discarded(self):
        self.assertEqual(
            sanitize_image_text("Employee Name: Alice Example\nSubmit"),
            "",
        )
        self.assertEqual(
            sanitize_image_text("Task code 123456; click Submit"),
            "Task code [REDACTED_ID]; click Submit",
        )


if __name__ == "__main__":
    unittest.main()
