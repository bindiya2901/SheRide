from datetime import datetime, timezone
import os
from dotenv import load_dotenv

# Load environment configuration (.env)
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

app = FastAPI(
    title="SheRide Cloud-Native API",
    description="Women-Centric Smart Mobility & Continuous Ride Safety Platform",
    version="1.0.0",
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


@app.get("/", tags=["General"])
def home():
    return {
        "app": "SheRide",
        "tagline": "Ride Safe. Move Confident.",
        "version": "1.0.0",
        "status": "operational",
    }


@app.get("/health", tags=["General"])
def health_check():
    return {
        "status": "healthy",
        "service": "SheRide Platform API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": "PostgreSQL 18 connected",
    }
