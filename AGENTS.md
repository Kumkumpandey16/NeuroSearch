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

## API Contracts

### POST /crawl
**Request:** `{"url": "string"}`  
**Response (success):** `{"success": true, "data": {"page_count": int, "chunk_count": int}}`  
**Response (error):** `{"success": false, "error": "string"}`  
**Validations:** URL must start with `http://` or `https://`; non-matching URLs return 400.

### POST /search
**Request:** `{"query": "string"}`  
**Response (success):** `{"success": true, "data": {"query": "string", "results": [{"text": "string", "source": "string", "score": float}, ...], "answer": "string"}}`  
**Response (error):** `{"success": false, "error": "string"}`  
**Validations:** Empty queries are rejected; vector store must have been indexed first.

### Processing Pipeline
1. **Crawl** → Extract markdown via `crawl4ai` (with `requests` fallback)
2. **Chunk** → Split markdown into paragraphs, filter nav junk, validate minimum length (8 words)
3. **Embed** → Generate embeddings for each chunk via sentence-transformers
4. **Index** → Store embeddings and metadata in ChromaDB; existing collection is cleared before indexing
5. **Search** → Query ChromaDB by embedding similarity, rerank by query-term overlap, generate answer via LLM or fallback summary

## Frontend Development

The frontend is a single-page static HTML app with vanilla JS (no framework). Key patterns:
- **State management:** DOM-backed (`document.getElementById`); history stored in memory
- **API calls:** Fetch with abort control for canceling in-flight requests; activeRequestId prevents race conditions
- **UI updates:** Query result rendering via `innerHTML` (sanitization not needed for internal data); empty state shown before first search
- **Styling:** CSS custom properties for color themes; `hidden` class for display toggling; lucide icons for UI elements

### Common updates to frontend:
- Add new input fields: Register in HTML, add to `SearchRequest` Pydantic model in [backend/api/main.py](backend/api/main.py#L30)
- Change result display: Modify `renderResults()` in [frontend/script.js](frontend/script.js#L80) and update response shape if needed
- Add new buttons: Follow existing pattern with loading state management via `toggleLoading()`

## Debugging & Troubleshooting

### Slow embedding generation
- First run loads the sentence-transformer model (~400MB); expect 1–2 minutes on first crawl
- Subsequent crawls reuse the model in memory; `SearchService.embedder` singleton persists across requests

### "AI server is unavailable" error
- Raised by `SearchService.crawl_and_index()` if embedding fails; check sentence-transformers library and GPU/CPU availability
- Check logs for detailed exception; may indicate out-of-memory or corrupted model cache

### No results in search
- Verify crawl succeeded: Check `POST /crawl` response and logs for chunk count > 0
- Check ChromaDB state: `data/chroma/` directory should contain collection metadata and embeddings
- Verify query is not empty (API rejects empty queries)

### Frontend won't connect to API
- API must be running: `uvicorn backend.api.main:app --host 0.0.0.0 --port 8000`
- Check browser console for network errors; CORS is enabled for all origins
- Ensure frontend is being served from `http://localhost:8000` (mounted via FastAPI static files)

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
- Enhanced API contracts section with request/response payloads and validation rules
- Added Processing Pipeline overview for understanding the RAG flow
- Documented frontend development patterns and common update scenarios  
- Added Debugging & Troubleshooting section with common issues and resolutions
- Improved clarity of embedding/chunking pipeline for faster diagnosis of issues
