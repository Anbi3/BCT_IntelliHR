"""Section-preserving deterministic chunks for Member B's source blocks."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from src.member_b_documents import DocumentBlock


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    source_filename: str
    section: str
    content_type: str
    order: int


def _split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        next_start = max(end - overlap, start + 1)
        next_boundary = text.find(" ", next_start, end)
        start = next_boundary + 1 if next_boundary >= 0 else next_start
    return chunks


def chunk_blocks(
    blocks: list[DocumentBlock],
    chunk_size: int = 500,
    overlap: int = 80,
) -> list[Chunk]:
    if chunk_size < 1:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size - 1")

    chunks: list[Chunk] = []
    for block in blocks:
        for part_index, text in enumerate(_split_text(block.text, chunk_size, overlap)):
            identity = "\0".join(
                (
                    block.source_filename.casefold(),
                    block.section.casefold(),
                    block.content_type,
                    str(block.order),
                    str(part_index),
                    text.casefold(),
                )
            )
            chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=text,
                    source_filename=block.source_filename,
                    section=block.section or "General",
                    content_type=block.content_type,
                    order=block.order,
                )
            )
    return chunks
