"""FastAPI ASGI wrapper around TickframePlatformService (for uvicorn / Docker / Windows deployment)."""
from __future__ import annotations

import os
from pathlib import Path

from app.platform.database import TickframeDatabase
from app.platform.http_server import dispatch_request
from app.platform.security import SlidingWindowRateLimiter
from app.platform.service import TickframePlatformService


def build_fastapi_app(db_path: str | Path | None = None, static_dir: Path | None = None):
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.staticfiles import StaticFiles

    resolved_db = Path(db_path or os.environ.get("TICKFRAME_DB_PATH", "LocalData/tickframe_platform.db"))
    service = TickframePlatformService(TickframeDatabase(resolved_db))
    limiter = SlidingWindowRateLimiter(max_requests=600, window_seconds=60)
    app = FastAPI(title="Tickframe Operational Platform (DEMO-ONLY)", version="1.0.0")

    @app.api_route("/api/v1/{full_path:path}", methods=["GET", "POST", "PUT", "OPTIONS"])
    async def api_router(full_path: str, request: Request):
        if request.method == "OPTIONS":
            return JSONResponse({}, status_code=204)
        body = await request.body()
        client_ip = request.client.host if request.client else "127.0.0.1"
        code, data = dispatch_request(
            service,
            limiter,
            request.method,
            f"/api/v1/{full_path}",
            dict(request.headers),
            body,
            client_ip=client_ip,
        )
        return JSONResponse(data, status_code=code, headers={"Cache-Control": "no-store"})

    if static_dir and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="dashboard")
    return app
