# Member B implementation

This branch adds Member B's assigned Timecard/email extraction, chunking,
validated ChromaDB upsert/retrieval, grounded answer generation, screenshot
retrieval, Streamlit UI, and five-question evaluation. Member A's
`src/ingest.py`, `src/query.py`, logger, and original README are unchanged.

## Setup and run

1. Install the project requirements:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and replace the `GEMINI_API_KEY` placeholder
   with a key from [Google AI Studio](https://aistudio.google.com/). Never
   share or commit `.env`. Gemini is required for answer generation and
   screenshot interpretation; RapidOCR runs locally.

3. Build the shared index and then add Member B's assigned sources:

   ```powershell
   python src/ingest.py
   python -m src.member_b_ingest
   ```

   Member B's ingestion only replaces chunks for the Timecard manual and HR
   email. Run it after Member A's ingestion if that ingestion recreates the
   ChromaDB collection.

4. Start the interface:

   ```powershell
   streamlit run app.py
   ```

   Screenshot files stay in memory and are not indexed or logged. The UI
   requires explicit consent before sending a screenshot to Gemini. If consent
   is not given, only the text question is processed.

5. Run Member B's five live evaluation questions:

   ```powershell
   python -m evals.run_member_b_evaluation
   ```

   Results are written to the ignored `logs/member_b_eval_results.json`.

Optional: set `ENABLE_DOCUMENT_VISION=true` in `.env` to send embedded manual
images to Gemini for descriptions. This is disabled by default; local OCR is
still performed. See [LIMITATIONS.md](./LIMITATIONS.md) for privacy and
evaluation caveats.
