from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Deque, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .core.config import get_settings
from .core.errors import envelope, install_handlers
from .database.session import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("alembic", "httpx", "httpcore"):          # keep the log free of migration / HTTP-client chatter
    logging.getLogger(noisy).setLevel(logging.WARNING)


class RateLimitAndTimeout:
    """Pure-ASGI middleware: per-client sliding-window rate limit, request timeout, security headers."""

    def __init__(self, app, per_minute: int, upload_per_minute: int, timeout: float) -> None:
        self.app, self.per_minute, self.upload_per_minute, self.timeout = app, per_minute, upload_per_minute, timeout
        self.hits: Dict[tuple, Deque[float]] = defaultdict(deque)

    def _allowed(self, key: tuple, limit: int) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        client = (scope.get("client") or ("unknown", 0))[0]
        path = scope["path"]
        is_upload = path.endswith("/projects/upload") and scope["method"] == "POST"
        if path.startswith("/api") and not (self._allowed((client, "all"), self.per_minute) and
                                             (not is_upload or self._allowed((client, "upload"), self.upload_per_minute))):
            resp = JSONResponse(envelope("rate_limited", "Too many requests; slow down and retry shortly."),
                                status_code=429, headers={"Retry-After": "10"})
            return await resp(scope, receive, send)
        started = False

        async def send_wrapper(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = list(message.get("headers", []))
                headers += [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                            (b"referrer-policy", b"no-referrer")]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await asyncio.wait_for(self.app(scope, receive, send_wrapper), timeout=self.timeout)
        except asyncio.TimeoutError:
            if not started:
                resp = JSONResponse(envelope("timeout", "The request took too long and was cancelled."), status_code=504)
                await resp(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan,
                  description="Software dependency intelligence, failure simulation and recovery analysis. "
                              "Convention: an edge A -> B means A depends on B.")
    install_handlers(app)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type"])
    app.add_middleware(RateLimitAndTimeout, per_minute=settings.rate_limit_per_minute,
                       upload_per_minute=settings.upload_rate_limit_per_minute, timeout=settings.request_timeout_seconds)
    app.include_router(router)

    dist = settings.frontend_dist
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        reserved = ("/api", "/docs", "/redoc", "/openapi.json")

        async def spa_or_404(request: Request, exc):
            """Single-page-app fallback: unknown browser (GET) paths get index.html; API paths keep a JSON 404."""
            path = request.url.path
            if request.method == "GET" and not path.startswith(reserved):
                candidate = (dist / path.lstrip("/")).resolve()
                if path != "/" and candidate.is_file() and dist.resolve() in candidate.parents:
                    return FileResponse(candidate)
                return FileResponse(dist / "index.html")
            return JSONResponse(envelope("not_found", "Resource not found"), status_code=404)

        app.add_exception_handler(404, spa_or_404)
    return app


app = create_app()
