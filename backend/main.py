from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import os
from dotenv import load_dotenv

# Load environment configuration (.env)
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.auth import router as auth_router
from backend.drivers import router as drivers_router
from backend.rides import router as rides_router
from backend.trip_guardian import router as trip_guardian_router
from backend.emergency import router as emergency_router
from backend.verification import router as verification_router
from backend.payments import router as payments_router
from backend.ai_helpdesk import router as ai_helpdesk_router
from backend.community import router as community_router
from backend.education import router as education_router
from backend.admin import router as admin_router
from backend.database import create_db_tables
from backend.seed import seed_demo_data

logger = logging.getLogger("sheride")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.getenv("SHERIDE_WEB_DIR", os.path.join(BASE_DIR, "frontend_web"))
INDEX_FILE = os.path.join(WEB_DIR, "index.html")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and seed demo data on boot (SQLite fallback or PostgreSQL)."""
    try:
        create_db_tables()
        logger.info("database tables ready")
    except Exception as exc:  # pragma: no cover - surfaced in deploy logs
        logger.warning("table creation failed: %s", exc)
    if os.getenv("SHERIDE_SKIP_SEED", "").lower() not in {"1", "true", "yes"}:
        try:
            created = seed_demo_data()
            logger.info("demo seed: %s", created)
        except Exception as exc:  # pragma: no cover - never block boot on seeding
            logger.warning("demo seeding failed: %s", exc)
    yield


app = FastAPI(
    title="SheRide Cloud-Native API",
    description="Women-Centric Smart Mobility & Continuous Ride Safety Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration for Flutter Web, Android Emulator & Desktop
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register All API Routers
app.include_router(auth_router)
app.include_router(drivers_router)
app.include_router(rides_router)
app.include_router(trip_guardian_router)
app.include_router(emergency_router)
app.include_router(verification_router)
app.include_router(payments_router)
app.include_router(ai_helpdesk_router)
app.include_router(community_router)
app.include_router(education_router)
app.include_router(admin_router)


@app.get("/health", tags=["General"])
def health_check():
    return {
        "status": "healthy",
        "service": "SheRide Platform API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": os.getenv("DATABASE_BACKEND", "sqlite"),
    }


@app.get("/api/v1/info", tags=["General"])
def api_info():
    return {
        "app": "SheRide",
        "tagline": "Ride Safe. Move Confident.",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/docs",
    }


# ---------------------------------------------------------------------------
# Web client (SheRide single-page app) served from the same origin as the API
# ---------------------------------------------------------------------------
if os.path.isdir(os.path.join(WEB_DIR, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(WEB_DIR, "assets")), name="assets")


@app.get("/", include_in_schema=False)
def serve_app():
    if os.path.isfile(INDEX_FILE):
        return FileResponse(INDEX_FILE)
    return JSONResponse(
        {
            "app": "SheRide",
            "tagline": "Ride Safe. Move Confident.",
            "version": "1.0.0",
            "status": "operational",
            "note": "Web client bundle not found; API is available under /api/v1.",
        }
    )


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """Serve static files and fall back to the SPA shell for client routes."""
    candidate = os.path.normpath(os.path.join(WEB_DIR, full_path))
    if candidate.startswith(os.path.abspath(WEB_DIR)) and os.path.isfile(candidate):
        return FileResponse(candidate)
    if os.path.isfile(INDEX_FILE):
        return FileResponse(INDEX_FILE)
    return JSONResponse({"detail": "Not Found"}, status_code=404)
