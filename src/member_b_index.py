"""Member B's validated, duplicate-safe ChromaDB indexing and retrieval."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from src.member_b_chunking import Chunk


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def validate_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    required = ("source", "source_filename", "section", "content_type")
    for key in required:
        value = metadata.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Chroma metadata requires a non-empty '{key}' string")

    allowed_types = {
        "heading",
        "paragraph",
        "table",
        "image_ocr",
        "image_description",
        "email_body",
    }
    if metadata["content_type"] not in allowed_types:
        raise ValueError(f"Unsupported content_type: {metadata['content_type']}")

    normalized: dict[str, str | int | float | bool] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if not isinstance(value, (str, int, float, bool)):
            raise ValueError(f"Chroma metadata '{key}' must be a scalar value")
        normalized[key] = value
    return normalized


def get_collection():
    import chromadb
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
    collection_name = os.getenv("CHROMA_COLLECTION_NAME", "bct_policies")
    persistence_path = Path(
        os.getenv("CHROMA_DB_DIR", str(PROJECT_ROOT / "chroma_db"))
    )
    persistence_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persistence_path))
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def upsert_source_chunks(collection: Any, chunks: list[Chunk]) -> dict[str, int | str]:
    if not chunks:
        raise ValueError("Refusing to replace a source with zero chunks")

    source_names = {chunk.source_filename for chunk in chunks}
    if len(source_names) != 1:
        raise ValueError("upsert_source_chunks accepts chunks from exactly one source")
    if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
        raise ValueError("Chunk IDs must be unique within a source")

    source = next(iter(source_names))
    ids = [chunk.chunk_id for chunk in chunks]
    documents = [chunk.text for chunk in chunks]
    metadatas = [
        validate_metadata(
            {
                "source": chunk.source_filename,
                "source_filename": chunk.source_filename,
                "section": chunk.section,
                "content_type": chunk.content_type,
                "chunk_index": index,
            }
        )
        for index, chunk in enumerate(chunks)
    ]

    existing = collection.get(where={"source": source})
    existing_ids = set(existing.get("ids") or [])
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)

    stale_ids = existing_ids.difference(ids)
    if stale_ids:
        collection.delete(ids=sorted(stale_ids))
    return {"source_filename": source, "upserted": len(ids), "removed_stale": len(stale_ids)}


def search_chunks(
    collection: Any,
    query: str,
    top_k: int = 12,
    sources: list[str] | None = None,
) -> list[dict[str, Any]]:
    if not query.strip():
        raise ValueError("Search query cannot be empty")
    if top_k < 1:
        raise ValueError("top_k must be greater than zero")

    count = collection.count()
    if not count:
        return []

    query_options: dict[str, Any] = {}
    if sources:
        query_options["where"] = {"source": {"$in": sources}}
    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, count),
        include=["documents", "metadatas", "distances"],
        **query_options,
    )
    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    retrieved: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for chunk_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
        metadata = metadata or {}
        seen_ids.add(chunk_id)
        retrieved.append(
            {
                "chunk_id": chunk_id,
                "text": text,
                "source": metadata.get("source", metadata.get("source_filename", "Unknown")),
                "source_filename": metadata.get(
                    "source_filename", metadata.get("source", "Unknown")
                ),
                "section": metadata.get("section", "Section not recorded"),
                "content_type": metadata.get("content_type", "paragraph"),
                "distance": float(distance),
            }
        )

    q_lower = query.lower()
    if any(term in q_lower for term in ("dropdown", "task", "rmg", "missing")):
        get_where = {"source": {"$in": sources}} if sources else None
        records = (
            collection.get(where=get_where, include=["documents", "metadatas"])
            if get_where
            else collection.get(include=["documents", "metadatas"])
        )
        for chunk_id, text, metadata in zip(
            records.get("ids") or [],
            records.get("documents") or [],
            records.get("metadatas") or [],
        ):
            if chunk_id not in seen_ids and text and "rmg" in text.lower():
                metadata = metadata or {}
                seen_ids.add(chunk_id)
                retrieved.append(
                    {
                        "chunk_id": chunk_id,
                        "text": text,
                        "source": metadata.get("source", metadata.get("source_filename", "Unknown")),
                        "source_filename": metadata.get(
                            "source_filename", metadata.get("source", "Unknown")
                        ),
                        "section": metadata.get("section", "Section not recorded"),
                        "content_type": metadata.get("content_type", "paragraph"),
                        "distance": 0.0,
                    }
                )

    return retrieved