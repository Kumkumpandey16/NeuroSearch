import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.search.semantic_search import SearchService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("neurosearch")

app = FastAPI(title="NeuroSearch", version="1.0.0")
_search_service = None
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_search_service() -> SearchService:
    global _search_service
    if _search_service is None:
        logger.info("Initializing SearchService (first use)...")
        _search_service = SearchService()
        logger.info("SearchService ready.")
    return _search_service


frontend_dir = Path(__file__).resolve().parents[2] / "frontend"


class CrawlRequest(BaseModel):
    url: str


class SearchRequest(BaseModel):
    query: str


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.exception("Validation error for %s", request.url.path)
    return JSONResponse(status_code=422, content={"success": False, "error": "Invalid request payload"})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception for %s", request.url.path)
    return JSONResponse(status_code=500, content={"success": False, "error": str(exc) or "Internal Server Error"})


@app.get("/status")
def status():
    return {"success": True, "data": {"status": "ok", "service": "NeuroSearch"}}


@app.post("/crawl")
def crawl(request: CrawlRequest):
    logger.info("Incoming crawl request: %s", request.url)
    if not request.url.startswith(("http://", "https://")):
        return JSONResponse(status_code=400, content={"success": False, "error": "Please provide a valid URL"})

    try:
        result = get_search_service().crawl_and_index(request.url)
        logger.info("Crawl completed for %s", request.url)
        if result.get("chunks", 0) == 0:
            return JSONResponse(
                status_code=422,
                content={"success": False, "error": "Crawl finished but produced 0 content chunks. Extraction likely failed."},
            )
        return {
            "success": True,
            "data": {
                "source": result["source"],
                "chunks": result["chunks"],
                "summary": result["summary"],
            },
        }
    except Exception as exc:
        logger.exception("Crawl failed for %s", request.url)
        return JSONResponse(status_code=500, content={"success": False, "error": str(exc)})


@app.post("/search")
def search(request: SearchRequest):
    logger.info("Incoming search request: %s", request.query)
    if not request.query.strip():
        return JSONResponse(status_code=400, content={"success": False, "error": "Query cannot be empty"})

    try:
        result = get_search_service().search(request.query)
        logger.info("Search completed for %s", request.query)
        return {"success": True, "data": result}
    except Exception as exc:
        logger.exception("Search failed for %s", request.query)
        return JSONResponse(status_code=500, content={"success": False, "error": str(exc)})


app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
