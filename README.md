# PaperTrail

PaperTrail is a cited document-intelligence API. It accepts PDFs, extracts their text, splits them into searchable chunks, and returns grounded answers with page citations.

This repository is being built as an interview-ready backend project: clean boundaries, testable services, explicit trade-offs, and a path from an in-memory MVP to PostgreSQL/pgvector, background workers, authentication, and observability.

## Current MVP

- Upload a PDF and store its extracted pages
- Split pages into overlapping chunks
- Search chunks with a deterministic lexical ranker
- Ask a question and receive relevant excerpts with page citations
- Return immediately with `processing`, `ready`, or `failed` document status
- Protect documents with bearer-token authentication and per-user ownership
- Generate answers through an extractive or OpenAI provider with citation validation
- Expose health, request-duration, and Prometheus-compatible metrics
- FastAPI OpenAPI documentation
- Unit tests for chunking and retrieval

The default hash provider is deterministic for development. For semantic embeddings, install the ML extra and set `EMBEDDING_PROVIDER=sentence-transformers`. PDF extraction and embedding now run as a background task, so the upload request does not wait for processing.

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

The container runs `alembic upgrade head` before starting the API. For a local database, run the same migration explicitly with `DATABASE_URL=... alembic upgrade head`.

For semantic embeddings, install the optional model dependency and select the provider:

```bash
pip install -e '.[ml]'
EMBEDDING_PROVIDER=sentence-transformers uvicorn papertrail.main:app --reload
```

Authentication and LLM configuration:

```bash
export JWT_SECRET='use-a-long-random-secret'
export LLM_PROVIDER=extractive  # use openai when OPENAI_API_KEY is configured
export OPENAI_API_KEY='your-key'
export OPENAI_MODEL='gpt-4o-mini'
```

Register first, then send the returned token as `Authorization: Bearer <token>` to upload, list, and ask about documents. The OpenAI provider is instructed to return page numbers, and PaperTrail discards citations that were not present in the retrieved evidence.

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
- [x] Background PDF ingestion with status tracking
- [x] Authentication and document ownership
- [x] LLM answer generation with citation validation
- [x] Database migrations, health checks, and request metrics
- [ ] Latency benchmarks and load testing

## Project layout

```text
papertrail/
├── papertrail/
│   ├── api.py                 # HTTP routes and schemas
│   ├── main.py                # application factory
│   ├── auth.py                # password hashing and bearer tokens
│   ├── database.py            # SQLAlchemy + pgvector models
│   ├── metrics.py             # request metrics middleware
│   └── services/
│       ├── chunking.py        # page-aware text chunking
│       ├── documents.py       # PDF extraction
│       └── retrieval.py       # ranked retrieval and citations
├── tests/
├── migrations/
└── pyproject.toml
```

