import unittest

from src.member_b_chunking import Chunk
from src.member_b_index import upsert_source_chunks, validate_metadata


class FakeCollection:
    def __init__(self):
        self.records = {}

    def get(self, where):
        source = where["source"]
        return {
            "ids": [
                chunk_id
                for chunk_id, record in self.records.items()
                if record["metadata"]["source"] == source
            ]
        }

    def upsert(self, ids, documents, metadatas):
        for chunk_id, document, metadata in zip(ids, documents, metadatas):
            self.records[chunk_id] = {"document": document, "metadata": metadata}

    def delete(self, ids):
        for chunk_id in ids:
            self.records.pop(chunk_id, None)


class IndexTests(unittest.TestCase):
    def test_metadata_requires_typed_source_and_section(self):
        valid = {
            "source": "Timecard User Manual.docx",
            "source_filename": "Timecard User Manual.docx",
            "section": "Timecard > Submission",
            "content_type": "paragraph",
            "chunk_index": 0,
        }
        self.assertEqual(validate_metadata(valid), valid)

        with self.assertRaises(ValueError):
            validate_metadata({**valid, "section": None})

    def test_upsert_replaces_stale_source_chunks_without_touching_other_sources(self):
        collection = FakeCollection()
        collection.records["old"] = {
            "document": "stale",
            "metadata": {"source": "Timecard User Manual.docx"},
        }
        collection.records["other"] = {
            "document": "keep",
            "metadata": {"source": "Claims User Manual.docx"},
        }
        chunk = Chunk(
            chunk_id="new",
            text="Submit the completed timecard.",
            source_filename="Timecard User Manual.docx",
            section="Timecard > Submission",
            content_type="paragraph",
            order=1,
        )

        result = upsert_source_chunks(collection, [chunk])

        self.assertEqual(result["removed_stale"], 1)
        self.assertIn("new", collection.records)
        self.assertIn("other", collection.records)
        self.assertNotIn("old", collection.records)


if __name__ == "__main__":
    unittest.main()
