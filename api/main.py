"""FastAPI application.

Development:  uvicorn api.main:create_app --factory --reload --port 8000   (Vite proxies /api to it)
Production:   build the React app (npm run build in frontend/) and this app serves it too.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.config import FRONTEND_DIST, Settings, load_settings
from api.routers import account, admin, auth, insights, plan, transactions
from utils.auth import initialize_auth_store
from utils.test_accounts import ensure_local_test_accounts


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    initialize_auth_store(settings.db_path)
    if settings.test_accounts_file is not None:
        ensure_local_test_accounts(settings.test_accounts_file, settings.db_path)

    app = FastAPI(title="FinSight AI API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings = settings
    for router in (auth.router, account.router, transactions.router, insights.router, plan.router, admin.router):
        app.include_router(router, prefix="/api")

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok"}

    if (FRONTEND_DIST / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404, "Not found.")
            candidate = (FRONTEND_DIST / path).resolve()
            if path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app
