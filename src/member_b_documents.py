"""Extraction helpers for Member B's Timecard manual and HR announcement email."""

from __future__ import annotations

import difflib
import hashlib
import os
import re
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path


@dataclass(frozen=True)
class DocumentBlock:
    text: str
    source_filename: str
    section: str
    content_type: str
    order: int


class _HTMLTextParser(HTMLParser):
    _BLOCK_TAGS = {"br", "div", "p", "li", "tr", "h1", "h2", "h3", "h4"}
    _HIDDEN_TAGS = {"script", "style", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._HIDDEN_TAGS:
            self.hidden_depth += 1
        elif tag in self._BLOCK_TAGS and not self.hidden_depth:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._HIDDEN_TAGS and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag in self._BLOCK_TAGS and not self.hidden_depth:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            self.parts.append(data)


def html_to_text(value: str) -> str:
    parser = _HTMLTextParser()
    parser.feed(value)
    parser.close()
    lines = [re.sub(r"\s+", " ", line).strip() for line in parser.parts]
    return "\n".join(line for line in lines if line)


def _decode_email_part(part: object) -> str:
    content = part.get_content()  # type: ignore[attr-defined]
    return content if isinstance(content, str) else ""


def parse_eml(raw_bytes: bytes, source_filename: str) -> list[DocumentBlock]:
    """Choose one canonical body from multipart alternatives; never index duplicates."""
    message = BytesParser(policy=policy.default).parsebytes(raw_bytes)
    plain_bodies: list[str] = []
    html_bodies: list[str] = []
    image_parts: list[bytes] = []

    for part in message.walk():
        if part.is_multipart():
            continue
        if part.get_content_maintype() == "image":
            if part.get_content_disposition() != "attachment":
                image_bytes = part.get_payload(decode=True)
                if image_bytes:
                    image_parts.append(image_bytes)
            continue
        if part.get_content_disposition() == "attachment":
            continue
        content_type = part.get_content_type()
        if content_type == "text/plain":
            plain_bodies.append(_decode_email_part(part))
        elif content_type == "text/html":
            html_bodies.append(html_to_text(_decode_email_part(part)))

    plain_body = "\n".join(body.strip() for body in plain_bodies if body.strip()).strip()
    html_body = "\n".join(body.strip() for body in html_bodies if body.strip()).strip()

    if plain_body and html_body:
        similarity = difflib.SequenceMatcher(
            None,
            re.sub(r"\W+", " ", plain_body.lower()).strip(),
            re.sub(r"\W+", " ", html_body.lower()).strip(),
        ).ratio()
        body = plain_body if similarity >= 0.55 or len(plain_body) >= len(html_body) else html_body
    else:
        body = plain_body or html_body

    subject = str(message.get("subject", "")).strip()
    date = str(message.get("date", "")).strip()
    header_lines = [f"Subject: {subject}"] if subject else []
    if date:
        header_lines.append(f"Date: {date}")
    text = "\n".join(header_lines + ([body] if body else [])).strip()
    if not text:
        raise ValueError(f"No readable text body found in {source_filename}")

    blocks = [
        DocumentBlock(
            text=text,
            source_filename=source_filename,
            section=subject or "HR announcement",
            content_type="email_body",
            order=0,
        )
    ]
    seen_hashes: set[str] = set()
    for image_bytes in image_parts:
        blocks.extend(
            _extract_image_text_blocks(
                image_bytes,
                source_filename,
                subject or "HR announcement",
                len(blocks),
                seen_hashes,
            )
        )
    return blocks


def extract_eml(path: Path) -> list[DocumentBlock]:
    return parse_eml(path.read_bytes(), path.name)


_UNSAFE_OCR_FIELD = re.compile(
    r"\b(employee|associate|resource)\s+(name|id|number|email)\b", re.IGNORECASE
)
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_LONG_NUMBER = re.compile(r"\b\d{5,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{8,}\d)(?!\w)")


def sanitize_image_text(text: str) -> str:
    """Drop OCR/vision output with sensitive identity fields; redact common identifiers."""
    if _UNSAFE_OCR_FIELD.search(text):
        return ""
    sanitized = _EMAIL.sub("[REDACTED_EMAIL]", text)
    sanitized = _PHONE.sub("[REDACTED_PHONE]", sanitized)
    return _LONG_NUMBER.sub("[REDACTED_ID]", sanitized).strip()


def _describe_image(image_bytes: bytes, context: str) -> str:
    if os.getenv("ENABLE_DOCUMENT_VISION", "false").strip().lower() != "true":
        return ""

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "ENABLE_DOCUMENT_VISION is true, but GEMINI_API_KEY is not configured."
        )

    from google import genai
    from google.genai import types

    import io
    from PIL import Image

    with Image.open(io.BytesIO(image_bytes)) as image:
        image_format = (image.format or "PNG").lower()
    mime_type = "image/jpeg" if image_format in {"jpg", "jpeg"} else f"image/{image_format}"
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            (
                "Describe only generic interface labels, controls, and workflow "
                f"context in this HR image. Context: {context}. "
                "Do not repeat or infer names, employee identifiers, or entered "
                "personal values. Do not invent policy rules."
            ),
        ],
    )
    if not response.text or not response.text.strip():
        return ""
    return sanitize_image_text(response.text.strip())


def _extract_image_text_blocks(
    image_bytes: bytes,
    source_filename: str,
    section: str,
    order: int,
    seen_hashes: set[str],
) -> list[DocumentBlock]:
    from PIL import Image
    import io

    image_hash = hashlib.sha256(image_bytes).hexdigest()
    if image_hash in seen_hashes:
        return []
    seen_hashes.add(image_hash)

    with Image.open(io.BytesIO(image_bytes)) as image:
        if image.width < 120 or image.height < 120:
            return []

    from rapidocr_onnxruntime import RapidOCR

    result, _ = RapidOCR()(image_bytes)
    ocr_text = "\n".join(
        item[1].strip()
        for item in (result or [])
        if len(item) > 1 and isinstance(item[1], str) and item[1].strip()
    )
    blocks: list[DocumentBlock] = []
    safe_ocr = sanitize_image_text(ocr_text)
    if safe_ocr:
        blocks.append(
            DocumentBlock(
                text=safe_ocr,
                source_filename=source_filename,
                section=section,
                content_type="image_ocr",
                order=order + len(blocks),
            )
        )

    description = _describe_image(image_bytes, section)
    if description:
        blocks.append(
            DocumentBlock(
                text=description,
                source_filename=source_filename,
                section=section,
                content_type="image_description",
                order=order + len(blocks),
            )
        )
    return blocks


def _extract_docx_images(
    paragraph: object,
    document: object,
    source_filename: str,
    section: str,
    order: int,
    seen_hashes: set[str],
) -> list[DocumentBlock]:
    from docx.oxml.ns import qn

    blocks: list[DocumentBlock] = []
    for blip in paragraph._p.iter(qn("a:blip")):  # type: ignore[attr-defined]
        relationship_id = blip.get(qn("r:embed"))
        if not relationship_id:
            continue
        image_bytes = document.part.related_parts[relationship_id].blob  # type: ignore[attr-defined]
        blocks.extend(
            _extract_image_text_blocks(
                image_bytes,
                source_filename,
                section,
                order + len(blocks),
                seen_hashes,
            )
        )
    return blocks


def extract_docx(path: Path) -> list[DocumentBlock]:
    """Extract ordered headings, paragraphs, header-aware table rows, and safe image text."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    blocks: list[DocumentBlock] = []
    heading_stack: list[str] = []
    seen_hashes: set[str] = set()
    order = 0

    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            style_name = getattr(paragraph.style, "name", "") or ""
            if text and style_name.lower().startswith("heading"):
                try:
                    level = int(style_name.rsplit(" ", 1)[-1])
                except ValueError:
                    level = 1
                heading_stack = heading_stack[: max(level - 1, 0)] + [text]
                blocks.append(
                    DocumentBlock(
                        text=text,
                        source_filename=path.name,
                        section=" > ".join(heading_stack),
                        content_type="heading",
                        order=order,
                    )
                )
                order += 1
            elif text:
                blocks.append(
                    DocumentBlock(
                        text=text,
                        source_filename=path.name,
                        section=" > ".join(heading_stack) or path.stem,
                        content_type="paragraph",
                        order=order,
                    )
                )
                order += 1

            image_blocks = _extract_docx_images(
                paragraph,
                document,
                path.name,
                " > ".join(heading_stack) or path.stem,
                order,
                seen_hashes,
            )
            blocks.extend(image_blocks)
            order += len(image_blocks)

        elif child.tag.endswith("}tbl"):
            table = Table(child, document)
            rows = [
                [" ".join(cell.text.split()) for cell in row.cells]
                for row in table.rows
            ]
            rows = [row for row in rows if any(row)]
            if not rows:
                continue
            headers = rows[0]
            body_rows = rows[1:] or rows
            for row in body_rows:
                paired = [
                    f"{headers[index]}: {value}"
                    if index < len(headers) and headers[index]
                    else value
                    for index, value in enumerate(row)
                    if value
                ]
                blocks.append(
                    DocumentBlock(
                        text=" | ".join(paired),
                        source_filename=path.name,
                        section=" > ".join(heading_stack) or path.stem,
                        content_type="table",
                        order=order,
                    )
                )
                order += 1

    if not any(block.text.strip() for block in blocks):
        raise ValueError(f"No readable content found in {path.name}")
    return blocks
