# NeuroSearch AI Agent Instructions

## Purpose
This repository implements an AI-powered search app named NeuroSearch. The backend is a Python FastAPI service that crawls websites, extracts text, creates embeddings, stores vectors in ChromaDB, and answers queries using retrieved context.

## Key files
- `README.md` — setup and run instructions
- `backend/api/main.py` — API endpoints, request handling, and frontend static asset mounting
- `backend/search/semantic_search.py` — core crawl/index/search business logic, ranking, and answer generation
- `backend/crawler/crawler.py` — page crawling and HTML-to-text extraction with `crawl4ai` fallback to `requests`
- `backend/database/vector_store.py` — ChromaDB persistence and query interface
- `backend/embeddings/embedder.py` — sentence-transformers embedding wrapper
- `backend/tests/test_rag_flow.py` — simple integration test for search payload structure

## Development workflow
- Install dependencies: `pip install -r requirements.txt`
- Run the app: `uvicorn backend.api.main:app --host 0.0.0.0 --port 8000`
- Run tests: `pytest`

## Project conventions
- The backend uses lazy initialization for `Embedder` and `VectorStore` instances in `SearchService`
- Crawling prefers `crawl4ai` if installed, otherwise falls back to `requests`
- Answer generation uses OpenAI or Gemini only when `OPENAI_API_KEY` or `GEMINI_API_KEY` is set; otherwise it returns a deterministic fallback summary
- The vector store persists under `data/chroma`; `VectorStore.clear()` deletes the collection before indexing a new site
- The frontend is static HTML/CSS/JS served from `frontend/`

## What to keep in mind
- `POST /crawl` accepts only `http://` or `https://` URLs
- `POST /search` rejects empty queries
- Search results are reranked by simple query-term overlap after Chroma similarity retrieval
- The repository is small and does not currently include production configuration, CI, or Docker setup

## When modifying code
- Preserve the single-source-of-truth behavior in `SearchService.search()` and `crawl_and_index()`
- Avoid introducing breaking changes to the API payloads used by the frontend
- Keep external AI key usage optional and fail gracefully when not configured
- Prefer small, targeted tests around backend behavior and vector store search results

## Agent Guidance

- **Quick commands:** Install deps with `pip install -r requirements.txt`. Run the API with `uvicorn backend.api.main:app --host 0.0.0.0 --port 8000`. Run tests with `pytest`.
- **Environment:** Set `OPENAI_API_KEY` or `GEMINI_API_KEY` to enable LLM-based answers. Ensure `data/chroma` is writable; `VectorStore.clear()` will delete the collection.
- **Heavy deps:** `sentence-transformers`, `torch`, `playwright` may require additional platform steps (large downloads, `playwright install`). Expect slow first-run embedding/model loads.
- **What to edit:** For search logic, inspect [backend/search/semantic_search.py](backend/search/semantic_search.py#L1). For crawling, see [backend/crawler/crawler.py](backend/crawler/crawler.py#L1). For embedding and persistence, see [backend/embeddings/embedder.py](backend/embeddings/embedder.py#L1) and [backend/database/vector_store.py](backend/database/vector_store.py#L1).
- **Frontend:** The static UI is under [frontend/index.html](frontend/index.html#L1) and [frontend/script.js](frontend/script.js#L1).
- **Tests & expectations:** See [backend/tests/test_rag_flow.py](backend/tests/test_rag_flow.py#L1). Tests may instantiate heavy components; prefer targeted unit tests when possible.
- **Agent behavior guidance:**
	- Link to key files rather than copy large docs; prefer modifying small, focused files.
	- Do not rely on external LLM keys being present; add graceful fallbacks or feature-gating when making changes that touch answer generation.
	- Preserve the single-site indexing assumption (code clears the collection before indexing).

## Change Log
- Added an "Agent Guidance" section to help AI agents quickly find run commands, environment notes, and key files.
