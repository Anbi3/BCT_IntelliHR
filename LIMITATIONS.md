# Member B implementation limitations

- Gemini answer generation and screenshot interpretation require a valid
  `GEMINI_API_KEY` in a local `.env` file. No API key is stored in this
  repository.
- Sending a screenshot to Gemini sends its contents to Google's service.
  The Streamlit UI requires explicit consent; screenshots are not saved to disk,
  indexed, or written to interaction logs.
- Embedded manual images are OCR-processed locally. OCR output containing
  identity-field labels is discarded; common email addresses, phone numbers,
  and long numeric identifiers are redacted. This is a conservative filter,
  not a guarantee of complete de-identification.
- Optional Gemini descriptions of document images are off by default. Setting
  `ENABLE_DOCUMENT_VISION=true` transmits those embedded images to Google.
- Image interpretation can be imperfect, particularly for blurry screenshots.
  It is used only to improve retrieval; official HR document passages remain
  the source of policy answers.
- The five evaluation cases use keyword and source checks as a screening
  measure. They do not prove semantic correctness; review the retrieved
  passages and answers manually.
- Retrieval quality depends on the shared ChromaDB embedding configuration and
  index. Rebuild the index if that embedding model changes.
