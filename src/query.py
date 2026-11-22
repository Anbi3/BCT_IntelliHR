"""
Query Engine for Bahwan CyberTek Company Policy Assistant.

Retrieves top-k relevant context chunks from the persistent ChromaDB collection,
generates a strictly grounded response using google-genai, cites source document
names, explicitly indicates when HR documents do not confirm an answer,
and logs every interaction via src/logger.py.
"""

import os
import sys
from typing import Dict, Any, List
from dotenv import load_dotenv
import chromadb
from google import genai

# Ensure project root is in sys.path for direct imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.logger import log_query

load_dotenv()

CHROMA_DB_DIR = "./chroma_db"
COLLECTION_NAME = "bct_policies"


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
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Please add it to your .env file.")

    primary_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    fallback_models = [primary_model, "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.1-flash-lite"]
    # De-duplicate while preserving order
    models_to_try = []
    for m in fallback_models:
        if m not in models_to_try:
            models_to_try.append(m)

    # 1. Connect to ChromaDB
    chroma_client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
    try:
        collection = chroma_client.get_collection(name=COLLECTION_NAME)
    except Exception as e:
        raise RuntimeError(
            f"Collection '{COLLECTION_NAME}' not found in '{CHROMA_DB_DIR}'. "
            "Please run 'python src/ingest.py' first."
        ) from e

    # 2. Retrieve top-k chunks
    results = collection.query(
        query_texts=[question],
        n_results=top_k
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    ids = results.get("ids", [[]])[0]

    retrieved_chunks = []
    sources_set = set()
    context_blocks = []

    for idx, doc_text in enumerate(documents):
        meta = metadatas[idx] if idx < len(metadatas) else {}
        chunk_id = ids[idx] if idx < len(ids) else f"chunk_{idx}"
        source = meta.get("source", "Unknown Document")
        sources_set.add(source)

        retrieved_chunks.append({
            "source": source,
            "chunk_id": chunk_id,
            "text": doc_text
        })

        context_blocks.append(
            f"--- Context Block {idx + 1} (Source: {source}, ID: {chunk_id}) ---\n{doc_text}"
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
                sources_set.add(source)
                retrieved_chunks.append({
                    "source": source,
                    "chunk_id": chunk_id,
                    "text": doc_text
                })
                context_blocks.append(
                    f"--- Context Block {len(context_blocks) + 1} (Source: {source}, ID: {chunk_id}) ---\n{doc_text}"
                )

    combined_context = "\n\n".join(context_blocks)
    sources_list = sorted(list(sources_set))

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
    answer = "No answer generated."

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[system_instruction + "\n\n" + user_prompt]
            )
            if response.text and response.text.strip():
                answer = response.text.strip()
                break
        except Exception as e:
            # If temporary 503 / 429, try next fallback model
            answer = f"Error generating answer from LLM: {str(e)}"
            continue

    # 4. Log the query and results
    log_query(
        question=question,
        retrieved_chunks=retrieved_chunks,
        answer=answer
    )

    return {
        "question": question,
        "answer": answer,
        "sources": sources_list,
        "retrieved_chunks": retrieved_chunks
    }


def main():
    """CLI Entry Point."""
    if len(sys.argv) > 1:
        query_text = " ".join(sys.argv[1:])
    else:
        query_text = "What are the rules and limits for attendance regularization?"

    print(f"\nQuerying Bahwan CyberTek Policy Assistant:")
    print(f"Question: {query_text}\n" + "-" * 50)

    result = run_query(query_text, top_k=8)

    print("\nANSWER:")
    print(result["answer"])
    print("\nSOURCES RETRIEVED:")
    for s in result["sources"]:
        print(f"  • {s}")
    print("\nInteraction logged to: logs/rag_logs.jsonl\n")


if __name__ == "__main__":
    main()