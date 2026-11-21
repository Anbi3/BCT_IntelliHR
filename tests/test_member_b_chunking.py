import unittest

from src.member_b_chunking import chunk_blocks
from src.member_b_documents import DocumentBlock


class ChunkingTests(unittest.TestCase):
    def test_chunks_are_stable_and_keep_source_section_metadata(self):
        block = DocumentBlock(
            text="policy step " * 120,
            source_filename="Timecard User Manual.docx",
            section="Timecard > Submission",
            content_type="paragraph",
            order=7,
        )

        first = chunk_blocks([block], chunk_size=120, overlap=20)
        second = chunk_blocks([block], chunk_size=120, overlap=20)

        self.assertGreater(len(first), 1)
        self.assertEqual([item.chunk_id for item in first], [item.chunk_id for item in second])
        self.assertTrue(all(item.source_filename == block.source_filename for item in first))
        self.assertTrue(all(item.section == block.section for item in first))
        self.assertTrue(all(len(item.text) <= 120 for item in first))

    def test_invalid_overlap_is_rejected(self):
        block = DocumentBlock("text", "policy.docx", "Section", "paragraph", 0)
        with self.assertRaises(ValueError):
            chunk_blocks([block], chunk_size=10, overlap=10)


if __name__ == "__main__":
    unittest.main()
