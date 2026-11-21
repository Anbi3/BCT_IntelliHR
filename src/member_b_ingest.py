"""Ingest Member B's assigned Timecard manual and 5-day-work-week email."""

from __future__ import annotations

import os
from pathlib import Path

from src.member_b_chunking import chunk_blocks
from src.member_b_documents import extract_docx, extract_eml
from src.member_b_index import get_collection, upsert_source_chunks


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data")))
ASSIGNED_SOURCES = (
    ("Timecard User Manual.docx", extract_docx),
    ("Update_ 5 Day Work Week - Effective 15 July 2026.eml", extract_eml),
)


def ingest_member_b_sources(data_dir: Path = DATA_DIR) -> list[dict[str, int | str]]:
    collection = get_collection()
    summaries: list[dict[str, int | str]] = []

    for filename, extractor in ASSIGNED_SOURCES:
        source_path = data_dir / filename
        if not source_path.is_file():
            raise FileNotFoundError(f"Required Member B source is missing: {source_path}")
        blocks = extractor(source_path)
        chunks = chunk_blocks(blocks)
        summary = upsert_source_chunks(collection, chunks)
        summary["blocks"] = len(blocks)
        summaries.append(summary)
        print(
            f"{filename}: {len(blocks)} blocks, {summary['upserted']} chunks, "
            f"{summary['removed_stale']} stale chunks removed"
        )
    return summaries


if __name__ == "__main__":
    ingest_member_b_sources()
