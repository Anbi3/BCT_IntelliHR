# Limitations & Operational Caveats — BCT IntelliHR

This document summarizes the practical boundaries, external dependencies, and design trade-offs of the **BCT IntelliHR** RAG assistant (`src/ingest.py`, `src/query.py`, `src/logger.py`, `src/eval.py`, and `app.py`).

## 1. External Gemini API Dependency & Transient `503 UNAVAILABLE` Spikes

* **Live API Requirement:** Answer generation (`src/query.py`), embedded diagram/image extraction (`src/ingest.py`), and benchmark execution (`src/eval.py`) require a valid `GEMINI_API_KEY` in `.env` and active Google Gemini API connectivity/quota.
* **High-Demand `503 UNAVAILABLE` Interruptions:** Even when local ChromaDB retrieval succeeds, upstream Gemini endpoints can return transient `503 UNAVAILABLE` (or `429` rate-limit) errors during traffic spikes.
  * `src/query.py` attempts an ordered list of fallback models (`GEMINI_MODEL`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`), but if every configured model fails, it raises a `RuntimeError` and no log entry is written to `logs/rag_logs.jsonl`.
  * In `app.py`, these failures are caught and displayed as a friendly retry callout rather than crashing the UI, requiring the user to retry after a short pause.

## 2. Strict Grounding & Out-of-Scope / Assumed Context

* **Closed Policy Knowledge Base:** Responses are strictly constrained to the 4 indexed HR manuals in `./data/` (`Claims User Manual.docx`, `Regularisiation User Manual.docx`, `Timecard User Manual.docx`, and `five_day_work_week.txt`). Non-policy or unsupported files in `./data/` (such as `.eml` files, `~$` lock files, or files matching `assessment`, `implementation`, or `brief`) are intentionally excluded.
* **Refusal on Unstated Context:** Because `src/query.py` instructs Gemini to answer solely from the retrieved excerpts and refuse unconfirmed claims, questions seeking external background, general HR conventions, or company abbreviations/definitions not explicitly written inside those 4 manuals will be declined (`"The provided HR policy documents do not contain or confirm information regarding..."`) rather than answered from general model knowledge.

## 3. Document Parsing, Image Extraction & Chunking Trade-offs

* **Embedded Visual / Diagram Extraction:** During ingestion (`src/ingest.py`), embedded images >= `100x100` pixels in `.docx` and `.pdf` files are sent to Gemini Vision to extract form labels, text, and flowchart/approval loop-back steps, with results cached in `logs/image_cache.json`. Dense embedded diagrams, overlapping arrows, or complex tables can still yield imperfect extractions, and transient Gemini API errors during ingestion leave that image uncached so `src/ingest.py` must be re-run to retry failed images.
* **Chunking & Retrieval Boundaries:** Policy text is split into ~500-character segments with ~80-character overlap (`106` total chunks across the 4 manuals). Default semantic retrieval (`top_k = 8`, adjustable `1`–`12` in `app.py`) plus the RMG keyword supplement in `src/query.py` handles standard queries well, but narrow edge cases or exact boundary phrasing split across distant sections may still be missed—use the expandable **Retrieved policy excerpts** view in `app.py` (or adjust `top_k`) to inspect the exact retrieved context.

## 4. Automated Evaluation Scope (`src/eval.py`)

* **Screening Heuristic vs. Semantic Proof:** Running `src/eval.py` against `evals/questions.json` (10 benchmark cases) checks required keyword coverage (`>= 70%` keyword match), valid non-empty source citations, and explicit refusal phrasing on Question 10. Passing these checks verifies baseline grounding and keyword presence, not full semantic accuracy or phrasing completeness—human review of `logs/eval_results.json` and retrieved excerpts remains important.
* **Mid-Suite Interruptions:** `src/eval.py` runs all 10 questions sequentially with a 1-second pause between queries and writes `logs/eval_results.json` at the end. If an upstream `503 UNAVAILABLE` or quota error causes `run_query` to raise mid-suite, the benchmark run stops early before writing the summary report and should be re-run once API capacity stabilizes.

## 5. Local Storage, Logging & Windows Re-Indexing

* **Local / Gitignored Artifacts:** `./chroma_db/` (persistent ChromaDB collection `bct_policies`) and the runtime files under `./logs/` (`logs/*.jsonl` and `logs/*.json`: `rag_logs.jsonl`, `image_cache.json`, `eval_results.json`) are local artifacts excluded from Git tracking rather than shared remote storage.
* **Re-Indexing & Windows File Locking:** Because `src/ingest.py` deletes and recreates `bct_policies` from scratch, re-run `.\.venv\Scripts\python.exe src\ingest.py` whenever policy manuals in `./data/` or chunking settings change. On Windows, avoid running `src/ingest.py` while another Python/Streamlit process is actively holding or querying `./chroma_db/`, as SQLite/ChromaDB file locks can block collection deletion or replacement.
