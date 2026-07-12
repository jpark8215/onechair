from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings, validate_settings
from app.api.health import router as health_router
from app.api.credentials import router as credentials_router
from app.api.conversations import router as conversations_router
from app.api.google_auth import router as google_auth_router
from app.api.calendar import router as calendar_router
from app.api.webhooks import router as webhooks_router
from app.api.stripe_auth import router as stripe_auth_router
from app.api.payments import router as payments_router
from app.api.stripe_webhooks import router as stripe_webhooks_router
from app.api.appointments import router as appointments_router
from app.api.stylists import router as stylists_router

# Validate settings at startup
validate_settings()

app = FastAPI(
    title="OneChair API",
    description="Automated SMS booking system for stylists",
    version="0.1.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router, prefix="/health", tags=["health"])
app.include_router(credentials_router, prefix="/api", tags=["credentials"])
app.include_router(conversations_router, prefix="/api", tags=["conversations"])
app.include_router(google_auth_router, prefix="/api", tags=["google_auth"])
app.include_router(calendar_router, prefix="/api", tags=["calendar"])
app.include_router(webhooks_router, prefix="/api", tags=["webhooks"])
app.include_router(stripe_auth_router, prefix="/api", tags=["stripe_auth"])
app.include_router(payments_router, prefix="/api", tags=["payments"])
app.include_router(stripe_webhooks_router, prefix="/api", tags=["stripe_webhooks"])
app.include_router(appointments_router, prefix="/api", tags=["appointments"])
app.include_router(stylists_router, prefix="/api", tags=["stylists"])


@app.get("/")
async def root():
    return {"message": "AI Receptionist API", "status": "running"}
