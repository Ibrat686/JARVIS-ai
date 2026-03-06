"""
jarvis/api/server.py
FastAPI remote-control server.
Run with: uvicorn jarvis.api.server:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import threading
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from jarvis.api.routes import router
from jarvis.config import settings
from jarvis.utils.logger import get_logger

log = get_logger(__name__)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="Jarvis Remote API",
    version=settings.APP_VERSION,
    description="REST API to control Jarvis remotely.",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/", include_in_schema=False)
async def mobile_panel():
    """Mobile-friendly control panel."""
    panel = Path(__file__).resolve().parents[2] / "jarvis" / "assets" / "panel.html"
    return FileResponse(str(panel), media_type="text/html")


# ------------------------------------------------------------------ #
#  Server runner (background thread)
# ------------------------------------------------------------------ #

_server_thread: threading.Thread | None = None


def start_server() -> None:
    """Launch the uvicorn server in a daemon thread."""
    global _server_thread

    def _run():
        uvicorn.run(
            app,
            host=settings.API_HOST,
            port=settings.API_PORT,
            log_level="warning",
        )

    _server_thread = threading.Thread(target=_run, daemon=True)
    _server_thread.start()
    log.info("API server started on %s:%d", settings.API_HOST, settings.API_PORT)
