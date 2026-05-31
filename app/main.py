"""FastAPI app: serves the UI and exposes the /api/analyze endpoint."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .analyzer import analyze
from .config import settings
from .llm import LLMError
from .scraper import ScrapeError, fetch_page

app = FastAPI(title="Roast My Landing Page", version="0.1.0")

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class AnalyzeRequest(BaseModel):
    url: str


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "engine": settings.describe_engine()}


@app.post("/api/analyze")
async def analyze_endpoint(req: AnalyzeRequest) -> JSONResponse:
    try:
        snapshot = await fetch_page(req.url)
        result = await analyze(snapshot)
        result["engine"] = settings.describe_engine()
        return JSONResponse(result)
    except ScrapeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except LLMError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)
    except Exception as exc:  # noqa: BLE001 - last-resort guard for the demo
        return JSONResponse({"error": f"Unexpected error: {exc}"}, status_code=500)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(_STATIC_DIR / "index.html")


# Serve CSS/JS/assets.
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")
