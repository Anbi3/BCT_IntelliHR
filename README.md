# BCT IntelliHR (Bahwan CyberTek HR Policy RAG Assistant)

An end-to-end Retrieval-Augmented Generation (RAG) assistant for Bahwan CyberTek (BCT) HR policies and operational procedures.

BCT IntelliHR allows employees and reviewers to query indexed BCT HR manuals through a command-line interface (`src/query.py`) or an interactive Streamlit web application (`app.py`). It extracts text, tables, and embedded workflow/UI visuals from policy documents in `./data/`, indexes overlapping chunks into a persistent local ChromaDB vector store (`./chroma_db`, collection `bct_policies`), generates strictly grounded answers with source citations via Google Gemini (`google-genai`), and logs every interaction to `logs/rag_logs.jsonl`.

---

## Architecture & Pipeline

1. **Ingestion & Indexing (`src/ingest.py`)**
   * Scans `./data/` for supported policy documents (`.docx`, `.txt`, `.pdf`) while skipping temporary lock files (`~$`), excluded patterns (`assessment`, `implementation`, `brief`), and unsupported extensions such as `.eml` (`Update_ 5 Day Work Week - Effective 15 July 2026.eml`).
   * Indexes the 4 BCT HR policy documents:
     * `Claims User Manual.docx`
     * `Regularisiation User Manual.docx`
     * `Timecard User Manual.docx`
     * `five_day_work_week.txt`
   * Extracts document paragraphs and tables, skips decorative images smaller than `100x100` pixels (via Pillow), and extracts visible text, form fields, and flowchart/approval loop-back steps from meaningful embedded visuals using Gemini Vision—cached by MD5 hash in `logs/image_cache.json`.
   * Splits extracted content into ~500-character overlapping chunks (~80-character overlap along natural word/line boundaries) and stores them with `source`, `chunk_index`, and `chunk_id` metadata in `./chroma_db/` under collection `bct_policies` (`106` chunks across the 4 policy files).

2. **Query & Grounded Generation (`src/query.py` & `src/logger.py`)**
   * Retrieves the top-`k` semantic chunks (`top_k = 8` by default) from `bct_policies` in ChromaDB (and supplements RMG escalation context when task/dropdown/RMG terms appear in the question).
   * Prompts Google Gemini (`google-genai`, with ordered model fallback) using strict grounding rules: answers must rely solely on retrieved excerpts, include specific policy details and source citations (e.g., `[Claims User Manual.docx]`), and explicitly state when the policy documents do not contain or confirm the requested information rather than guessing.
   * Logs every completed query, retrieved chunks, generated answer, and timestamp via `src/logger.py` to `logs/rag_logs.jsonl`.

3. **Benchmark Evaluation (`src/eval.py` & `evals/questions.json`)**
   * Executes the 10-question ground-truth benchmark suite in `evals/questions.json` covering claims, attendance regularization, timecards, the 5-day work week, and an out-of-scope grounding check (Question 10).
   * Evaluates required policy keywords, valid source citations, and explicit refusal on unconfirmed topics, printing a pass/fail summary and writing detailed results to `logs/eval_results.json`.

4. **Interactive Web UI (`app.py`)**
   * Streamlit interface featuring a styled deep navy-indigo sidebar, live `Indexed policy chunks` metric (`106`), expandable `Indexed Policy Manuals (4)` overview, `top_k` slider (`1`–`12`, default `8`), `Clear chat`, and `Export JSON` transcript download (`intellihr_chat_session.json`).
   * Includes interactive category-tagged starter prompts (Claims, Attendance Regularization, Timecard Rules, 5-Day Work Week), live `st.status` progress feedback, source filename pills, expandable `Retrieved policy excerpts` cards (`Excerpt #N`, source badge, `chunk_id`, and formatted text), and friendly error callout boxes.

---

## Repository Structure

```text
BCT_IntelliHR_repo/
├── app.py                  # Streamlit web UI for interactive HR policy Q&A
├── src/
│   ├── __init__.py         # Package marker for src
│   ├── ingest.py           # Document parser, Gemini Vision image extractor/cache, chunker, ChromaDB indexer
│   ├── query.py            # ChromaDB retriever, grounded Gemini prompt + fallback, CLI entry point
│   ├── logger.py           # JSONL interaction logger (logs/rag_logs.jsonl)
│   └── eval.py             # 10-question benchmark runner and grader (logs/eval_results.json)
├── evals/
│   └── questions.json      # 10 ground-truth HR policy & grounding benchmark cases
├── data/                   # Source HR policy manuals (4 policy files -> 106 chunks)
├── chroma_db/              # Persistent local ChromaDB store (collection: bct_policies)
├── logs/                   # Runtime image cache, rag_logs.jsonl, and eval_results.json
├── .env.example            # Environment variable template
├── requirements.txt        # Python dependencies
├── LIMITATIONS.md          # Scope, grounding, caching, and evaluation caveats
└── README.md               # Project overview and walkthrough instructions
```

---

## Setup & Run (Windows PowerShell)

### 1. Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and set your Google AI Studio API key:

```powershell
Copy-Item .env.example .env
notepad .env
```

In `.env`, set:
* `GEMINI_API_KEY` — your Google Gemini API key (never commit `.env`)
* `GEMINI_MODEL` — preferred Gemini model name (for example, `gemini-3.5-flash-lite`)

### 3. Ingest policy documents into ChromaDB

Run the ingestion pipeline to parse `./data/`, extract cached/visual diagram content, and populate `./chroma_db/` (`bct_policies`):

```powershell
.\.venv\Scripts\python.exe src\ingest.py
```

### 4. Query from the CLI (`src/query.py`)

```powershell
.\.venv\Scripts\python.exe src\query.py "What is the maximum limit for total normal hours entered on a timecard for India-based associates compared to non-India associates?"
```

### 5. Run the 10-question evaluation benchmark (`src/eval.py`)

```powershell
.\.venv\Scripts\python.exe src\eval.py
```

### 6. Launch the Streamlit web UI (`app.py`)

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

---

## Operational Notes & Limitations

* **Transient Gemini `503 UNAVAILABLE` Errors:** During upstream Gemini API high-demand spikes, a model endpoint may temporarily return `503 UNAVAILABLE`. `src/query.py` automatically attempts configured fallback models, and `app.py` displays a friendly retry callout if all configured models fail during a transient spike. Wait a few seconds and re-submit your query if this occurs.
* **Known Limitations:** See [LIMITATIONS.md](LIMITATIONS.md) for notes on API key requirements, image extraction behavior, keyword-based evaluation checks, and ChromaDB index dependencies.
