"""Grounded Member B query and temporary screenshot retrieval flow."""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from src.member_b_index import get_collection, search_chunks


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")
INSUFFICIENT_EVIDENCE = (
    "The available official HR documents do not contain sufficient information "
    "to answer this question. Please contact your Reporting Manager or HR."
)
MAX_SCREENSHOT_BYTES = 5 * 1024 * 1024
MAX_SCREENSHOT_PIXELS = 20_000_000
MEMBER_B_SOURCES = [
    "Timecard User Manual.docx",
    "Update_ 5 Day Work Week - Effective 15 July 2026.eml",
]


def _api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def validate_screenshot(image_bytes: bytes) -> str:
    if not image_bytes:
        raise ValueError("The uploaded screenshot is empty.")
    if len(image_bytes) > MAX_SCREENSHOT_BYTES:
        raise ValueError("Screenshot exceeds the 5 MB upload limit.")

    from PIL import Image

    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image_format = (image.format or "").lower()
            if image_format not in {"png", "jpeg"}:
                raise ValueError("Upload a PNG or JPEG screenshot.")
            if image.width * image.height > MAX_SCREENSHOT_PIXELS:
                raise ValueError("Screenshot dimensions exceed the supported limit.")
            image.verify()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("The uploaded file is not a valid PNG or JPEG image.") from exc
    return "image/jpeg" if image_format == "jpeg" else "image/png"


def _interpret_screenshot(image_bytes: bytes, mime_type: str, question: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=_api_key())
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            (
                "Describe the visible application/screen, generic controls, and any "
                "relevant error message to help retrieve an official HR manual section. "
                f"Employee question: {question}\n"
                "Do not include names, employee IDs, contact details, or entered "
                "personal values. The screenshot is not an HR policy source."
            ),
        ],
    )
    if not response.text or not response.text.strip():
        raise RuntimeError("Gemini Vision returned no screenshot interpretation.")
    return response.text.strip()


def _grounded_answer(
    question: str,
    retrieved: list[dict[str, Any]],
) -> tuple[str, bool]:
    if not retrieved:
        return INSUFFICIENT_EVIDENCE, False

    api_key = _api_key()
    if not api_key:
        return (
            "Gemini is not configured. Add GEMINI_API_KEY to the local .env file "
            "to generate an answer. Retrieved official source excerpts are shown below.",
            False,
        )

    from google import genai

    evidence = "\n\n".join(
        (
            f"Document: {item['source_filename']}\n"
            f"Section: {item['section']}\n"
            f"Evidence:\n{item['text']}"
        )
        for item in retrieved
    )
    system_instruction = (
        "You are a BCT HR assistant. Use only the official HR evidence below. "
        "A screenshot may have helped select evidence but is not itself evidence. "
        "Do not fill gaps with general HR knowledge. Include all exact numbers, "
        "hour limits or thresholds (such as 9 hours and 8 hours when present), "
        "escalation teams/contacts or tasks (such as RMG when present), and "
        "workflow steps found in the evidence. Only if the provided HR evidence "
        "does not address the question at all, respond with this exact fallback: "
        f"{INSUFFICIENT_EVIDENCE} "
        "Cite every procedural or policy statement as "
        "[Source: exact filename > exact section]."
    )
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=[system_instruction, f"HR EVIDENCE:\n{evidence}\n\nQUESTION:\n{question}"],
    )
    if not response.text or not response.text.strip():
        raise RuntimeError("Gemini returned an empty answer.")
    answer = response.text.strip()
    lower_answer = answer.lower()
    sufficient = not any(
        phrase in lower_answer
        for phrase in ("do not contain sufficient", "not enough information", "insufficient evidence")
    )
    return answer, sufficient


def answer_question(
    question: str,
    screenshot_bytes: bytes | None = None,
    *,
    allow_external_screenshot: bool = False,
    top_k: int = 8,
    log: bool = True,
) -> dict[str, Any]:
    question = question.strip()
    if not question:
        raise ValueError("Enter an HR question before submitting.")
    if screenshot_bytes is not None and not allow_external_screenshot:
        raise ValueError(
            "Screenshot analysis requires consent because the image is sent to Google Gemini."
        )

    screenshot_observation = None
    retrieval_query = question
    if screenshot_bytes is not None:
        mime_type = validate_screenshot(screenshot_bytes)
        if _api_key():
            screenshot_observation = _interpret_screenshot(
                screenshot_bytes, mime_type, question
            )
            retrieval_query = f"{question}\nVisible screen context: {screenshot_observation}"

    collection = get_collection()
    if collection.count() == 0:
        raise RuntimeError(
            "The HR knowledge base is empty. Run the ingestion commands in MEMBER_B.md."
        )
    assigned_records = collection.get(
        where={"source": {"$in": MEMBER_B_SOURCES}}
    )
    if not assigned_records.get("ids"):
        raise RuntimeError(
            "Member B's Timecard and HR email sources are not indexed. "
            "Run 'python -m src.member_b_ingest' after the shared ingestion."
        )
    retrieved = search_chunks(
        collection,
        retrieval_query,
        top_k=top_k,
        sources=MEMBER_B_SOURCES,
    )
    answer, evidence_sufficient = _grounded_answer(question, retrieved)
    result = {
        "question": question,
        "answer": answer,
        "sources": retrieved,
        "evidence_sufficient": evidence_sufficient,
        "screenshot_analyzed": screenshot_observation is not None,
        "screenshot_note": (
            "Screenshot context was used only to improve retrieval; official HR "
            "documents remain the answer source."
            if screenshot_observation
            else None
        ),
    }

    if log:
        from src.logger import log_query

        log_query(
            question=question,
            retrieved_chunks=[
                {
                    "source": item["source"],
                    "chunk_id": item["chunk_id"],
                    "text": item["text"],
                }
                for item in retrieved
            ],
            answer=answer,
        )
    return result