"""FastAPI Enterprise Backend Entrypoint for RA pi (Regulatory & Pharma Intelligence)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import ROOT_DIR, settings
from backend.db.database import db_session, init_database
from backend.db.seed import seed_database
from backend.routers import core_ops, governance_reports, intelligence_ai


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()
    with db_session() as conn:
        seed_database(conn)
    yield


app = FastAPI(
    title="RA π — Pharmaceutical Regulatory Intelligence API",
    description="Enterprise modular REST backend for RA π (Regulatory & Pharma Intelligence).",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

assets_dir = ROOT_DIR / "assets"
assets_dir.mkdir(parents=True, exist_ok=True)
app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

app.include_router(core_ops.router, prefix="/api", tags=["Core Operations (Modules 01-05)"])
app.include_router(intelligence_ai.router, prefix="/api", tags=["AI Intelligence & Copilot (Modules 06-08)"])
app.include_router(governance_reports.router, prefix="/api", tags=["Governance & Reporting (Modules 09-12)"])


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "runtime": settings.get_safe_status(),
    }


static_out_dir = ROOT_DIR / "frontend" / "out"
if static_out_dir.exists() and (static_out_dir / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(static_out_dir), html=True), name="spa")
