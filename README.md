# IntelliHR (BCT Company Policy Assistant)

An AI-powered Bahwan CyberTek Company Policy Assistant using Retrieval-Augmented Generation (RAG).

IntelliHR allows associates to ask questions about Bahwan CyberTek HR policies and procedures through a CLI or interactive web interface. It extracts text, tables, and embedded workflow diagrams from policy documents, stores semantic chunks in a persistent local ChromaDB vector store, and uses Google Gemini to generate strictly context-grounded answers with source citations.

## Features

- **Multimodal Document Processing:** Extracts text and tables from `.docx`, `.txt`, and `.pdf` policy files while filtering out non-policy briefs/announcements.
- **Vision Diagram Extraction & Caching:** Skips decorative icons (`< 100x100 px`) via Pillow, transcribes workflow diagrams and UI screenshots using Gemini Vision, and caches results by MD5 hash in `logs/image_cache.json`.
- **Boundary-Aware Overlapping Chunking:** Splits documents into ~500-character segments with ~80-character overlap along natural word/line boundaries while preserving `source`, `chunk_index`, and `chunk_id` metadata.
- **Persistent Semantic Search:** Indexes and queries document chunks locally using ChromaDB (`./chroma_db`, collection `bct_policies`).
- **Context-Grounded Answers:** Uses Google Gemini (`google-genai`) with strict grounding constraints to answer solely from retrieved policy excerpts and abstain when information is unconfirmed.
- **Source Citations:** Displays the exact policy filenames and retrieved chunks used to generate each response.
- **Interactive Interface & CLI:** Supports both direct CLI queries (`src/query.py`) and a web interface (`app.py`).
- **Query Audit Logging:** Appends every question, retrieved chunk list, and generated answer as a JSON line in `logs/rag_logs.jsonl`.
- **Automated Evaluation & Tests:** Includes a 10-question benchmark suite (`evals/questions.json` + `src/eval.py`) and pytest unit tests (`tests/`).

## Technology Stack

| Component | Technology |
| :--- | :--- |
| Programming Language | Python 3.11+ |
| LLM & Vision Provider | Google Gemini (`google-genai`) |
| LLM Model | `gemini-3.1-flash-lite` (configurable via `.env`) |
| Vector Database | ChromaDB (`./chroma_db`, persistent local storage) |
| Document Processing | `python-docx`, `pypdf` |
| Image Filtering & Hashing | Pillow, Python `hashlib` (MD5) |
| Frontend / App Entry | `app.py` (Web UI) & CLI (`src/query.py`) |
| Testing & Configuration | `pytest`, `python-dotenv` |

## Architecture

```text
             Policy Documents (./data/)
                        |
                        v
          Policy File Filter & Parser
           (.docx tables/text, .txt, .pdf)
                        |
                        v
        Multimodal Image Extractor & Cache
       (Pillow >= 100px + MD5 + Gemini Vision)
                        |
                        v
        Boundary-Aware Overlapping Chunker
            (~500 chars / ~80 overlap)
                        |
                        v
        ChromaDB Persistent Vector Index
            (./chroma_db -> bct_policies)
                        |
                        |
User Question           |
      |                 |
      v                 |
Top-K Semantic          |
 Retrieval  <-----------+
 (top_k = 4)
      |
      v
Strict Grounding Prompt + Google Gemini
      |
      +-----------------------------> JSONL Audit Logger
      |                               (logs/rag_logs.jsonl)
      v
Grounded Answer + Source Citations
 (CLI / app.py / Evaluation Suite)