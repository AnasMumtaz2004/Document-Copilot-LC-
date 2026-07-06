# Document Copilot — Backend

FastAPI + LangGraph backend that parses Letter of Credit documents, checks
them against the LC terms and UCP 600 / ISBP 821, and produces an MT799
discrepancy notice.

## Prerequisites

- Python 3.13+ and [uv](https://docs.astral.sh/uv/)
- **Tesseract OCR** and **Poppler**, only needed for the OCR fallback path
  (`Agents/Doc_Parser/tools.py`) used when a PDF has no extractable text
  layer (e.g. a scanned document). If these aren't installed, that path
  silently returns no text and the document is treated as unparseable —
  there's no error message pointing at a missing system dependency.
  - Windows: install Tesseract from the UB-Mannheim build and Poppler from
    the oschwartz10612/poppler-windows releases, then add both `bin/`
    folders to `PATH`.
  - macOS: `brew install tesseract poppler`
  - Linux: `apt install tesseract-ocr poppler-utils`

## Setup

```
uv sync
cp .env.example .env   # then fill in GROQ_API_KEY (and APP_API_KEY, see below)
uv run python -m scripts.run_ingest   # builds the UCP/ISBP vector store once
uv run python main.py
```

## Environment variables

See `.env.example`. `APP_API_KEY` is optional for local development (a
startup warning is printed if it's unset) but should be set before the API
is reachable from anywhere other than localhost — see `api/auth.py`.
