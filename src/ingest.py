"""
Document Ingestion Pipeline for Bahwan CyberTek Company Policy Assistant.

Reads .txt, .docx, and .pdf documents from ./data/, extracts text, tables,
and embedded images (using google-genai for meaningful visual data while
filtering out decorative logos < 100x100px), chunks content into ~500-char
segments with ~80-char overlap, and indexes them into a persistent local ChromaDB.
"""

import os
import sys
import time
import io
import json
import hashlib
from typing import List, Dict, Tuple, Any
from pathlib import Path
from PIL import Image
from dotenv import load_dotenv
import docx
import pypdf
import chromadb
from google import genai
from google.genai import errors

# Load environment variables (.env)
load_dotenv()

DATA_DIR = "./data"
CHROMA_DB_DIR = "./chroma_db"
COLLECTION_NAME = "bct_policies"
IMAGE_CACHE_PATH = "logs/image_cache.json"

# Files to exclude from HR policy ingestion (e.g. project briefs, guides)
EXCLUDED_PATTERNS = ["assessment", "implementation", "brief"]


def is_hr_policy_file(filename: str) -> bool:
    """
    Check if a file should be ingested as an HR policy document.
    Filters out non-supported files, temporary lock files (~$),
    and assessment briefs / implementation guides.
    """
    lower = filename.lower()

    # Skip temporary lock files
    if filename.startswith("~$"):
        return False

    # Skip assessment briefs or implementation guides as requested
    for pattern in EXCLUDED_PATTERNS:
        if pattern in lower:
            return False

    # Accept supported extensions
    return lower.endswith((".txt", ".docx", ".pdf"))


def get_image_hash(image_bytes: bytes) -> str:
    """Compute MD5 hash of image bytes for caching."""
    return hashlib.md5(image_bytes).hexdigest()


def load_image_cache() -> Dict[str, str]:
    """Load previously extracted image descriptions from cache."""
    if os.path.exists(IMAGE_CACHE_PATH):
        try:
            with open(IMAGE_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_image_cache(cache: Dict[str, str]) -> None:
    """Save image extraction cache to disk."""
    os.makedirs(os.path.dirname(IMAGE_CACHE_PATH), exist_ok=True)
    with open(IMAGE_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


def extract_meaningful_image_text(
    image_bytes: bytes,
    client: genai.Client,
    model_name: str,
    cache: Dict[str, str],
    image_label: str = ""
) -> Tuple[str, bool]:
    """
    Examines an image: skips decorative images smaller than 100x100px.
    Uses Gemini to extract visible text, form fields, and flowchart steps.
    Returns (extracted_text, is_meaningful).
    """
    try:
        image = Image.open(io.BytesIO(image_bytes))
    except Exception as e:
        print(f"    [Warning] Could not open image {image_label}: {e}")
        return "", False

    w, h = image.size
    # Skip small decorative logos/icons smaller than 100x100 pixels
    if w < 100 or h < 100:
        return "", False

    img_hash = get_image_hash(image_bytes)
    if img_hash in cache:
        cached_val = cache[img_hash]
        if cached_val == "SKIP" or not cached_val.strip():
            return "", False
        return cached_val, True

    # Prompt Gemini for OCR / flowchart / form field extraction
    prompt = (
        "Extract all visible text, labels, form fields, and flowchart/workflow steps "
        "from this document image. Focus on policy details, sequential steps, approval criteria, "
        "condition branches (e.g. Reject vs. Approve actions), and any loop-back or return arrows "
        "showing where an item goes after rejection (such as returning to the user/associate to "
        "edit, save, submit, or resubmit). "
        "If this image is purely decorative, a company logo, or has no informative text, "
        "reply strictly with 'SKIP'."
    )

    try:
        # Pause 1 second before calling Gemini for image to respect rate limits
        time.sleep(1.0)
        response = client.models.generate_content(
            model=model_name,
            contents=[image, prompt]
        )
        extracted = response.text.strip() if response.text else ""

        if not extracted or extracted.upper() == "SKIP" or "SKIP" in extracted.split():
            cache[img_hash] = "SKIP"
            save_image_cache(cache)
            return "", False

        cache[img_hash] = extracted
        save_image_cache(cache)
        return extracted, True

    except Exception as e:
        print(f"    [Error] Failed to process image {image_label} with Gemini: {e}")
        return "", False


def parse_txt_file(file_path: str) -> str:
    """Read a plain text document."""
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        return f.read().strip()


def parse_docx_file(
    file_path: str,
    client: genai.Client,
    model_name: str,
    cache: Dict[str, str]
) -> Tuple[str, int]:
    """
    Extract paragraphs, tables, and embedded images from a .docx file.
    Returns (combined_text, meaningful_images_count).
    """
    doc = docx.Document(file_path)
    filename = os.path.basename(file_path)
    parts = []
    meaningful_images = 0

    # 1. Extract paragraphs
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            parts.append(txt)

    # 2. Extract tables
    for table in doc.tables:
        for row in table.rows:
            row_cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(row_cells):
                parts.append(" | ".join(row_cells))

    # 3. Extract embedded images via document relationships
    for r_id, rel in doc.part.rels.items():
        if "image" in rel.target_ref:
            try:
                img_data = rel.target_part.blob
                label = f"{filename}:{rel.target_ref}"
                img_text, is_meaningful = extract_meaningful_image_text(
                    img_data, client, model_name, cache, image_label=label
                )
                if is_meaningful and img_text:
                    meaningful_images += 1
                    parts.append(f"\n[Visual Data / Diagram from {filename} ({rel.target_ref})]:\n{img_text}\n")
            except Exception as e:
                print(f"    [Warning] Failed reading image relation {r_id} in {filename}: {e}")

    combined = "\n\n".join(parts)
    return combined, meaningful_images


def parse_pdf_file(
    file_path: str,
    client: genai.Client,
    model_name: str,
    cache: Dict[str, str]
) -> Tuple[str, int]:
    """
    Extract text and embedded images from a .pdf file.
    Returns (combined_text, meaningful_images_count).
    """
    reader = pypdf.PdfReader(file_path)
    filename = os.path.basename(file_path)
    parts = []
    meaningful_images = 0

    for page_idx, page in enumerate(reader.pages):
        # Extract text from page
        text = page.extract_text()
        if text and text.strip():
            parts.append(text.strip())

        # Extract embedded images from page
        try:
            for img_idx, img_obj in enumerate(page.images):
                label = f"{filename}:page{page_idx+1}_img{img_idx+1}"
                img_text, is_meaningful = extract_meaningful_image_text(
                    img_obj.data, client, model_name, cache, image_label=label
                )
                if is_meaningful and img_text:
                    meaningful_images += 1
                    parts.append(f"\n[Visual Data from {filename} Page {page_idx+1}]:\n{img_text}\n")
        except Exception as e:
            print(f"    [Warning] Image extraction on page {page_idx+1} of {filename}: {e}")

    combined = "\n\n".join(parts)
    return combined, meaningful_images


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> List[str]:
    """
    Chunk text into ~500-character segments with ~80-character overlap.
    Preserves natural word and sentence boundaries to avoid splitting
    bullet points or critical clauses.
    """
    text = text.strip()
    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)

    while start < len(text):
        end = min(start + chunk_size, len(text))

        # Look for natural breaking points (space or newline) in the cut window
        if end < len(text):
            search_window = text[start + step : end]
            last_space = max(search_window.rfind(" "), search_window.rfind("\n"))
            if last_space != -1:
                end = start + step + last_space + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        # Advance start position ensuring true ~80-character overlap
        start = max(start + 1, end - overlap)
        while start < len(text) and text[start] in (" ", "\n", "\r", "\t"):
            start += 1

    return chunks


def ingest_documents(
    data_dir: str = DATA_DIR,
    chroma_dir: str = CHROMA_DB_DIR,
    collection_name: str = COLLECTION_NAME
) -> Dict[str, Any]:
    """
    Main ingestion function. Reads docs from data_dir, chunks them,
    and indexes them in ChromaDB.
    """
    # Initialize Gemini client
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Please add it to your .env file.")

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    client = genai.Client(api_key=api_key)

    # Load image cache
    image_cache = load_image_cache()

    # Discover valid policy files
    all_files = sorted(os.listdir(data_dir))
    policy_files = [f for f in all_files if is_hr_policy_file(f)]
    skipped_files = [f for f in all_files if f not in policy_files and not f.startswith(".")]

    print("==================================================")
    print("  Bahwan CyberTek Policy Ingestion Pipeline")
    print("==================================================")
    print(f"Found {len(policy_files)} policy file(s) in {data_dir}:")
    for f in policy_files:
        print(f"  • {f}")
    if skipped_files:
        print(f"Skipped {len(skipped_files)} non-policy / excluded file(s):")
        for f in skipped_files:
            print(f"  [Skipped] {f}")

    total_images_extracted = 0
    all_chunks = []
    all_metadatas = []
    all_ids = []

    # Process each document
    for filename in policy_files:
        file_path = os.path.join(data_dir, filename)
        print(f"\nProcessing '{filename}'...")
        meaningful_images = 0

        if filename.endswith(".txt"):
            doc_text = parse_txt_file(file_path)
        elif filename.endswith(".docx"):
            doc_text, meaningful_images = parse_docx_file(
                file_path, client, model_name, image_cache
            )
        elif filename.endswith(".pdf"):
            doc_text, meaningful_images = parse_pdf_file(
                file_path, client, model_name, image_cache
            )
        else:
            continue

        total_images_extracted += meaningful_images
        print(f"  Extracted {len(doc_text)} characters, {meaningful_images} meaningful image(s).")

        # Chunk document text
        chunks = chunk_text(doc_text, chunk_size=500, overlap=80)
        print(f"  Generated {len(chunks)} chunk(s).")

        # Prepare metadata and IDs
        clean_name = Path(filename).stem.replace(" ", "_")
        for idx, chunk in enumerate(chunks):
            chunk_id = f"{clean_name}_{idx}"
            chunk_text_with_context = f"[{filename}]:\n{chunk}"
            all_ids.append(chunk_id)
            all_chunks.append(chunk_text_with_context)
            all_metadatas.append({
                "source": filename,
                "chunk_index": idx,
                "chunk_id": chunk_id
            })

    # Store into persistent local ChromaDB
    print("\nInitializing local ChromaDB storage...")
    chroma_client = chromadb.PersistentClient(path=chroma_dir)

    # Clean reset: delete old collection if exists so re-ingestion is idempotent
    try:
        chroma_client.delete_collection(collection_name)
        print(f"  Cleaned previous collection '{collection_name}'.")
    except Exception:
        pass

    collection = chroma_client.create_collection(name=collection_name)

    # Batch insert chunks
    BATCH_SIZE = 100
    for i in range(0, len(all_chunks), BATCH_SIZE):
        batch_end = i + BATCH_SIZE
        collection.add(
            ids=all_ids[i:batch_end],
            documents=all_chunks[i:batch_end],
            metadatas=all_metadatas[i:batch_end]
        )

    # Summary
    print("\n==================================================")
    print("  INGESTION SUMMARY")
    print("==================================================")
    print(f"Files Processed:           {len(policy_files)}")
    print(f"Meaningful Images Extracted: {total_images_extracted}")
    print(f"Total Chunks Indexed:      {len(all_chunks)}")
    print(f"Persistent Database Path:  {os.path.abspath(chroma_dir)}")
    print("==================================================\n")

    return {
        "files_processed": policy_files,
        "meaningful_images": total_images_extracted,
        "total_chunks": len(all_chunks)
    }


if __name__ == "__main__":
    ingest_documents()