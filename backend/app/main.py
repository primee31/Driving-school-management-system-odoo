import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1 import auth, courses_instructors, crm, finance_analytics, fleet, scheduling, theory_licence
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.models import *  # noqa: F401,F403 — ensure all 28 models register with SQLAlchemy metadata
from app.services.common import ensure_default_settings

logger = logging.getLogger("firstgear")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Alembic (`alembic upgrade head`) is the single source of truth for schema management.
    # Only auto-create tables if explicitly opted in (e.g. ephemeral local dev).
    if settings.AUTO_CREATE_SCHEMA and not settings.is_production:
        Base.metadata.create_all(bind=engine)
    try:
        db = SessionLocal()
        try:
            ensure_default_settings(db)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Skipping default settings sync at startup (run alembic upgrade head first): %s", exc)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="Unified Driving School Management System API for FirstGear Driving School, Pune (Supabase PostgreSQL ready).",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


@app.exception_handler(Exception)
async def global_safe_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again later."},
    )


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(crm.router, prefix=API_PREFIX)
app.include_router(courses_instructors.router, prefix=API_PREFIX)
app.include_router(scheduling.router, prefix=API_PREFIX)
app.include_router(theory_licence.router, prefix=API_PREFIX)
app.include_router(fleet.router, prefix=API_PREFIX)
app.include_router(finance_analytics.router, prefix=API_PREFIX)


@app.get("/api/health")
def health_check():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": "2.0.0",
        "database_dialect": engine.dialect.name,
        "database_connected": db_ok,
        "supabase_pooler": settings.is_supabase_pooler,
        "supabase_api_configured": bool(settings.SUPABASE_URL),
    }


# Serve built frontend / SPA static assets if present (never serves private uploads/)
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
