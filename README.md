# Bahwan CyberTek (BCT) Company Policy Assistant

A clean, modular, and beginner-friendly Python Retrieval-Augmented Generation (RAG) assistant for Bahwan CyberTek HR and workplace policies. This system ingests company manuals, extracts text and workflow diagrams (including multimodal OCR for flowcharts and tables), stores semantic chunks in a persistent local vector database, and generates strictly grounded answers citing source documents.

---

## 📁 Repository Structure

```
.
├── data/                                 # Raw policy manuals (.docx, .txt, .pdf)
│   ├── Claims User Manual.docx           # Claim creation, pre-requisites & approval workflow
│   ├── Regularisiation User Manual.docx  # Attendance regularization options & limits
│   ├── Timecard User Manual.docx         # Time entry rules, hour caps (India vs. non-India)
│   ├── five_day_work_week.txt            # 5-day work week policy, cut-offs & LOP terms
│   └── Update_ 5 Day Work Week...eml     # Email announcement (ignored by policy ingest)
├── evals/
│   └── questions.json                    # 10 benchmark ground-truth test questions & expected answers
├── logs/
│   ├── rag_logs.jsonl                    # Query interaction logs (question, retrieved chunks, answer)
│   ├── eval_results.json                 # Evaluation results and pass/fail summary
│   └── image_cache.json                  # Multimodal image extraction cache
├── src/
│   ├── __init__.py
│   ├── logger.py                         # JSON Lines logger for RAG interactions
│   ├── ingest.py                         # Document parser, multimodal image extractor, chunker & ChromaDB indexer
│   ├── query.py                          # Grounded retrieval & response generator with source citations
│   └── eval.py                           # 10-question evaluation benchmark runner & grader
├── .env.example                          # Template for environment variables
├── requirements.txt                      # Project dependencies
└── README.md                             # Documentation & walkthrough guide
```

---

## 🚀 Setup & Installation

### 1. Prerequisites
- Python 3.10 or higher (Python 3.11 recommended)
- A Google Gemini API Key from [Google AI Studio](https://aistudio.google.com/)

### 2. Create and Activate Virtual Environment

**On Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**On Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env` and set your API key:
```bash
cp .env.example .env
```
Inside `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
```

---

## 🏃 Run Commands

### 1. Ingest Documents (`src/ingest.py`)
Parses all `.txt`, `.docx`, and `.pdf` files from `./data/`, filters out decorative icons, extracts workflow diagrams and tables using Gemini Vision, chunks text, and stores them in local ChromaDB:
```bash
python src/ingest.py
```

### 2. Query Policy Assistant (`src/query.py`)
Run an interactive query from the command line:
```bash
python src/query.py "What are the rules and hour limits for attendance regularization?"
```
Or query from another script:
```python
from src.query import run_query

result = run_query("What happens if a claim is rejected by the approver?", top_k=4)
print(result["answer"])
print(result["sources"])
```

### 3. Run Benchmark Evaluations (`src/eval.py`)
Executes all 10 ground-truth questions from `evals/questions.json`, evaluates responses, writes results to `logs/eval_results.json`, and outputs the pass rate:
```bash
python src/eval.py
```

---

## 🧠 Architectural Overview

### 1. Multimodal Document Parsing & Image Extraction
- **File Filtering**: Only ingests supported policy formats (`.docx`, `.txt`, `.pdf`). Project briefs or implementation guides (e.g. filenames containing `assessment`, `brief`, or `implementation`) are explicitly ignored to keep HR policy strictly separated.
- **Table & Text Extraction**: `.docx` files extract full paragraph structures and format tables as readable markdown rows.
- **Multimodal Visual Extraction**: Embedded images (e.g., flowcharts, navigation trees, and forms) are extracted via document relationships. Images with dimensions smaller than 100x100 pixels (such as decorative icons or headers) are skipped using `Pillow`. Meaningful diagrams (such as the Claims approval flowchart) are processed using `google-genai` to convert visual swimlanes, decision boxes, and labels into clear text representations.
- **Image Caching**: Extracted image descriptions are cached by image MD5 hash in `logs/image_cache.json`, preventing redundant API calls on subsequent runs.

### 2. Chunking Strategy
- **Chunk Size**: Approximately ~500 characters.
- **Overlap**: ~80 characters.
- **Boundary Preservation**: The chunker searches for natural sentence/word boundaries (whitespace) near the cut-off to avoid severing words or numbers mid-token.
- **Metadata**: Every chunk preserves its origin `source` (document filename), `chunk_index`, and unique `chunk_id`.

### 3. Retrieval & Storage
- **ChromaDB**: Stored in `./chroma_db` using a persistent client collection (`bct_policies`).
- **Idempotency**: Running `ingest.py` resets and recreates the collection, ensuring zero duplicate records upon re-ingestion.
- **Top-K Retrieval**: `src/query.py` retrieves the top-4 most semantically relevant chunks for each user query.

### 4. Grounded Response Generation
- The LLM receives the retrieved context excerpts and is instructed with strict grounding constraints:
  1. Base responses strictly on provided excerpts.
  2. Cite source documents (e.g., `[Claims User Manual.docx]`, `[five_day_work_week.txt]`).
  3. If a question asks about a policy not present in the documents (e.g., pet relocation), explicitly declare that the policy documents do not contain or confirm the information.

### 5. Interaction Logging
- Every query is logged via `src/logger.py` to `logs/rag_logs.jsonl`.
- Each record appends a single JSON line containing:
  - `timestamp`: ISO-formatted string
  - `question`: User query
  - `retrieved_chunks`: List of retrieved context chunks (with `source`, `chunk_id`, and `text`)
  - `answer`: LLM-generated response

### 6. Evaluation Suite
- Located in `evals/questions.json` and executed by `src/eval.py`.
- Covers all 4 policy documents and core scenarios:
  1. Claim prerequisites (`Claims User Manual.docx`)
  2. Rejection loop from workflow diagram (`Claims User Manual.docx`)
  3. Regularization options (`Regularisiation User Manual.docx`)
  4. Regularization limits (<9h, >7h, 15-day rule) (`Regularisiation User Manual.docx`)
  5. Missed to swipe conditions (`Regularisiation User Manual.docx`)
  6. 5-day work week eligibility (`five_day_work_week.txt`)
  7. 5-day work week LOP salary impact & 21st cut-off (`five_day_work_week.txt`)
  8. Timecard normal hour caps (India: 9h vs. Non-India: 8h) (`Timecard User Manual.docx`)
  9. Missing timecard task resolution via RMG team (`Timecard User Manual.docx`)
  10. Strict grounding negative test (Pet care reimbursement)
- Outputs detailed pass/fail justification to `logs/eval_results.json` and prints the final pass rate.

---

## 👥 Team & Submission Notes
- **Author**: Bahwan CyberTek AI Project Team
- **Repository Setup**:
  - Code is structured cleanly into `src/`, `evals/`, `logs/`, and `data/` modules.
  - Follows PEP 8 guidelines with readable docstrings and inline commentary designed for live code walkthroughs.
  - Secrets and API keys are stored strictly in `.env` (excluded via `.gitignore`).
