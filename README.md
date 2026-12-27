# PaperTrail

PaperTrail is a cited document-intelligence API. It accepts PDFs, extracts their text, splits them into searchable chunks, and returns grounded answers with page citations.

This repository is being built as an interview-ready backend project: clean boundaries, testable services, explicit trade-offs, and a path from an in-memory MVP to PostgreSQL/pgvector, background workers, authentication, and observability.

## Current MVP

- Upload a PDF and store its extracted pages
- Split pages into overlapping chunks
- Search chunks with a deterministic lexical ranker
- Ask a question and receive relevant excerpts with page citations
- FastAPI OpenAPI documentation
- Unit tests for chunking and retrieval

The lexical ranker is intentional for the first milestone. It keeps the project runnable without an API key or model download. The repository now also includes a PostgreSQL/pgvector persistence layer and a replaceable embedding-provider interface. The local hash provider is deterministic for development; it is deliberately documented as a bridge to a real embedding model.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn papertrail.main:app --reload
```

Open <http://127.0.0.1:8000/docs> for the API.

To run PostgreSQL with pgvector:

```bash
docker compose up --build
```

## Test

```bash
pytest
```

## Roadmap

- [x] PDF ingestion and page-aware chunking
- [x] Search and cited retrieval endpoint
- [x] Unit tests and typed service boundaries
- [x] PostgreSQL + pgvector persistence layer
- [x] Replaceable embedding-provider interface
- [ ] Background ingestion jobs
- [ ] Authentication and document ownership
- [ ] LLM answer generation with citation validation
- [ ] Docker Compose, CI, metrics, and latency benchmarks

## Project layout

```text
papertrail/
├── papertrail/
│   ├── api.py                 # HTTP routes and schemas
│   ├── main.py                # application factory
│   └── services/
│       ├── chunking.py        # page-aware text chunking
│       ├── documents.py       # PDF extraction
│       └── retrieval.py       # ranked retrieval and citations
├── tests/
└── pyproject.toml
```

