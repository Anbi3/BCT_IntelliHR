"""
Query Engine for Bahwan CyberTek Company Policy Assistant.

Retrieves top-k relevant context chunks from the persistent ChromaDB collection,
generates a strictly grounded response using google-genai, cites source document
names, explicitly indicates when HR documents do not confirm an answer,
and logs every interaction via src/logger.py.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import chromadb
from dotenv import load_dotenv
from google import genai

# Anchor paths to the repository root so execution works from any directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.logger import log_query  # noqa: E402

load_dotenv(PROJECT_ROOT / ".env")

CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", str(PROJECT_ROOT / "chroma_db"))
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "bct_policies")
DEFAULT_LOG_PATH = str(PROJECT_ROOT / "logs" / "rag_logs.jsonl")


def format_context(retrieved_chunks: List[Dict[str, Any]]) -> str:
    """Format retrieved chunks into numbered context blocks for the Gemini prompt."""
    context_blocks = [
        f"--- Context Block {idx + 1} "
        f"(Source: {chunk.get('source', 'Unknown Document')}, "
        f"ID: {chunk.get('chunk_id', f'chunk_{idx}')}) ---\n"
        f"{chunk.get('text', '')}"
        for idx, chunk in enumerate(retrieved_chunks)
    ]
    return "\n\n".join(context_blocks)


def format_sources(retrieved_chunks: List[Dict[str, Any]]) -> List[str]:
    """Return a sorted, deduplicated list of source filenames from retrieved chunks."""
    return sorted(
        {
            chunk.get("source", "Unknown Document")
            for chunk in retrieved_chunks
            if chunk.get("source")
        }
    )


def run_query(question: str, top_k: int = 8) -> Dict[str, Any]:
    """
    Execute a RAG query:
    1. Retrieve top-k relevant chunks from ChromaDB.
    2. Format context and prompt Gemini with strict grounding guidelines.
    3. Generate answer citing document sources or stating unavailability.
    4. Log query to logs/rag_logs.jsonl.
    5. Return structured result dict.

    Parameters:
    - question (str): The user query.
    - top_k (int): Number of chunks to retrieve (default: 8).

    Returns:
    - dict with keys: 'question', 'answer', 'sources', 'retrieved_chunks'.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Please add it to your .env file.")

    primary_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    fallback_models = [
        primary_model,
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
    ]
    models_to_try: List[str] = []
    for model_name in fallback_models:
        if model_name and model_name not in models_to_try:
            models_to_try.append(model_name)

    # 1. Connect to ChromaDB
    chroma_client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
    try:
        collection = chroma_client.get_collection(name=COLLECTION_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"Collection '{COLLECTION_NAME}' not found in '{CHROMA_DB_DIR}'. "
            "Please run 'python src/ingest.py' first."
        ) from exc

    # 2. Retrieve top-k chunks
    results = collection.query(
        query_texts=[question],
        n_results=top_k,
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    ids = results.get("ids", [[]])[0]

    retrieved_chunks: List[Dict[str, Any]] = []
    for idx, doc_text in enumerate(documents):
        meta = metadatas[idx] if idx < len(metadatas) and metadatas[idx] else {}
        chunk_id = ids[idx] if idx < len(ids) else f"chunk_{idx}"
        source = meta.get("source", "Unknown Document")
        retrieved_chunks.append(
            {
                "source": source,
                "chunk_id": chunk_id,
                "text": doc_text,
            }
        )

    # Ensure RMG task-dropdown escalation chunks are included when relevant
    seen_ids = {item["chunk_id"] for item in retrieved_chunks}
    q_lower = question.lower()
    if any(term in q_lower for term in ("dropdown", "task", "rmg", "missing")):
        all_records = collection.get(include=["documents", "metadatas"])
        for chunk_id, doc_text, meta in zip(
            all_records.get("ids") or [],
            all_records.get("documents") or [],
            all_records.get("metadatas") or [],
        ):
            if chunk_id not in seen_ids and doc_text and "rmg" in doc_text.lower():
                meta = meta or {}
                source = meta.get("source", "Unknown Document")
                seen_ids.add(chunk_id)
                retrieved_chunks.append(
                    {
                        "source": source,
                        "chunk_id": chunk_id,
                        "text": doc_text,
                    }
                )

    combined_context = format_context(retrieved_chunks)
    sources_list = format_sources(retrieved_chunks)

    # 3. Formulate grounded prompt for Gemini
    system_instruction = (
        "You are the Bahwan CyberTek (BCT) Company Policy Assistant. "
        "Your task is to answer employee HR questions accurately and strictly based on the provided context.\n\n"
        "STRICT GROUNDING & QUALITY RULES:\n"
        "1. Base your answer solely on the supplied context excerpts. Do not fabricate, assume, or extrapolate policies.\n"
        "2. Be complete and detail-oriented: when explaining policies, include all specific eligibility groups, grades, "
        "roles (such as contractors), hour thresholds/limits (including both India and non-India limits), "
        "escalation teams/contacts (such as RMG), workflow loop-backs/resubmissions, and conditions mentioned in the text.\n"
        "3. If the context contains the answer, explain it clearly and cite the relevant source document name(s) "
        "(e.g., [Claims User Manual.docx], [five_day_work_week.txt]).\n"
        "4. If the supplied documents do NOT contain the information needed to confirm the answer, "
        "explicitly state: 'The provided HR policy documents do not contain or confirm information regarding [topic].'\n"
        "5. Keep the tone helpful, professional, and clear."
    )

    user_prompt = (
        f"CONTEXT EXCERPTS FROM HR DOCUMENTS:\n"
        f"{combined_context}\n\n"
        f"EMPLOYEE QUESTION:\n"
        f"{question}\n\n"
        f"ANSWER (with citations or explicit statement of non-confirmation):"
    )

    client = genai.Client(api_key=api_key)
    answer = ""
    last_error: Exception | None = None

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[system_instruction + "\n\n" + user_prompt],
            )
            if response.text and response.text.strip():
                answer = response.text.strip()
                last_error = None
                break
        except Exception as exc:
            last_error = exc
            continue

    if not answer:
        if last_error is not None:
            raise RuntimeError(
                f"All configured Gemini models failed ({', '.join(models_to_try)}). "
                f"Last error: {last_error}"
            ) from last_error
        raise RuntimeError(
            f"All configured Gemini models ({', '.join(models_to_try)}) returned an empty response."
        )

    # 4. Log the query and results
    log_query(
        question=question,
        retrieved_chunks=retrieved_chunks,
        answer=answer,
        log_path=DEFAULT_LOG_PATH,
    )

    return {
        "question": question,
        "answer": answer,
        "sources": sources_list,
        "retrieved_chunks": retrieved_chunks,
    }


def main() -> None:
    """CLI Entry Point."""
    if len(sys.argv) > 1:
        query_text = " ".join(sys.argv[1:])
    else:
        query_text = "What are the rules and limits for attendance regularization?"

    print("\nQuerying Bahwan CyberTek Policy Assistant:")
    print(f"Question: {query_text}\n" + "-" * 50)

    result = run_query(query_text, top_k=8)

    print("\nANSWER:")
    print(result["answer"])
    print("\nSOURCES RETRIEVED:")
    for source in result["sources"]:
        print(f"  • {source}")
    print(f"\nInteraction logged to: {DEFAULT_LOG_PATH}\n")


if __name__ == "__main__":
    main()