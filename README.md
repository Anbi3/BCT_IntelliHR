IntelliHR (BCT Company Policy Assistant)

An AI-powered Bahwan CyberTek Company Policy Assistant using Retrieval-Augmented Generation (RAG).

IntelliHR allows associates to ask questions about Bahwan CyberTek HR policies and procedures through a CLI or interactive web interface. It extracts text, tables, and embedded workflow diagrams from policy documents, stores semantic chunks in a persistent local ChromaDB vector store, and uses Google Gemini to generate strictly context-grounded answers with source citations.

Features

Multimodal Document Processing: Extracts text and tables from .docx, .txt, and .pdf policy files while filtering out non-policy briefs/announcements.

Vision Diagram Extraction & Caching: Skips decorative icons (< 100x100 px) via Pillow, transcribes workflow diagrams and UI screenshots using Gemini Vision, and caches results by MD5 hash in logs/image_cache.json.

Boundary-Aware Overlapping Chunking: Splits documents into ~500-character segments with ~80-character overlap along natural word/line boundaries while preserving source, chunk_index, and chunk_id metadata.

Persistent Semantic Search: Indexes and queries document chunks locally using ChromaDB (./chroma_db, collection bct_policies).

Context-Grounded Answers: Uses Google Gemini (google-genai) with strict grounding constraints to answer solely from retrieved policy excerpts and abstain when information is unconfirmed.

Source Citations: Displays the exact policy filenames and retrieved chunks used to generate each response.

Interactive Interface & CLI: Supports both direct CLI queries (src/query.py) and a web interface (app.py).

Query Audit Logging: Appends every question, retrieved chunk list, and generated answer as a JSON line in logs/rag_logs.jsonl.

Automated Evaluation & Tests: Includes a 10-question benchmark suite (evals/questions.json + src/eval.py) and pytest unit tests (tests/).

Technology Stack

Component

Technology

Programming Language

Python 3.11+

LLM & Vision Provider

Google Gemini (google-genai)

LLM Model

gemini-3.1-flash-lite (configurable via .env)

Vector Database

ChromaDB (./chroma_db, persistent local storage)

Document Processing

python-docx, pypdf

Image Filtering & Hashing

Pillow, Python hashlib (MD5)

Frontend / App Entry

app.py (Web UI) & CLI (src/query.py)

Testing & Configuration

pytest, python-dotenv

Architecture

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


Project Structure

BCT_IntelliHR/
│
├── app.py                              # Interactive application UI wrapper
├── requirements.txt                    # Python dependencies
├── README.md                           # Project documentation
├── LIMITATIONS.md                      # Known system constraints and trade-offs
├── MEMBER_B.md                         # Module notes and evaluation walkthrough
├── .gitignore                          # Excludes .env, .venv, chroma_db, logs, caches
├── .env.example                        # Environment variable template
│
├── src/
│   ├── __init__.py
│   ├── ingest.py                       # File filter, parser, vision extractor, chunker & ChromaDB indexer
│   ├── query.py                        # Top-K retrieval, strict grounding & Gemini response generator
│   ├── logger.py                       # Append-only JSONL query logger
│   ├── eval.py                         # 10-question benchmark runner & answer grader
│   ├── member_b_documents.py           # Modular document loading helpers
│   ├── member_b_chunking.py            # Modular text chunking helpers
│   ├── member_b_index.py               # Modular vector indexing helpers
│   ├── member_b_ingest.py              # Modular ingestion orchestration
│   └── member_b_rag.py                 # Modular RAG retrieval & generation
│
├── evals/
│   ├── questions.json                  # 10 ground-truth benchmark questions & expected criteria
│   ├── member_b_questions.json         # Additional evaluation question set
│   └── run_member_b_evaluation.py      # Evaluation runner script
│
├── tests/
│   ├── test_member_b_documents.py      # Unit tests for document parsing
│   ├── test_member_b_chunking.py       # Unit tests for chunking
│   ├── test_member_b_index.py          # Unit tests for vector indexing
│   └── test_member_b_rag.py            # Unit tests for RAG retrieval & grounding
│
├── data/                               # Original HR policy documents
├── chroma_db/                          # Local persistent ChromaDB store (generated locally)
└── logs/                               # Query logs, image cache & eval reports (generated locally)


Getting Started

Prerequisites

Python 3.11 or higher

A valid Google Gemini API Key

Installation

Clone the repository (or navigate to your local project folder):

git clone <repository-url>
cd BCT_IntelliHR


Create and activate a virtual environment:

python -m venv .venv


Windows (PowerShell):

.\.venv\Scripts\Activate.ps1


Linux / macOS:

source .venv/bin/activate


Install dependencies:

pip install -r requirements.txt


Environment Configuration

IntelliHR uses the Google Gemini API (google-genai) for multimodal diagram transcription and grounded answer generation.

Generate an API key from Google AI Studio.

Copy .env.example and rename the copy to .env:

Windows (PowerShell):

Copy-Item .env.example .env


Linux / macOS:

cp .env.example .env


Add your API key and model name inside .env:

GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.1-flash-lite


Security Note: Never commit your actual .env file or API key to GitHub.

Usage

1. Ingest Policy Documents

Place your policy documents (.docx, .pdf, .txt) inside the ./data/ directory, then run the ingestion pipeline to parse, extract diagrams, chunk, and index them into ChromaDB:

python src/ingest.py


2. Query via Web Interface

Launch the interactive web application:

python app.py


3. Query via CLI

Ask questions directly from the command line:

python src/query.py


4. Run Evaluations & Unit Tests

Run the 10-question benchmark evaluation:

python src/eval.py


Run the pytest unit test suite:

pytest
