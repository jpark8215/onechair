from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.health import router as health_router
from app.api.credentials import router as credentials_router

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


@app.get("/")
async def root():
    return {"message": "AI Receptionist API", "status": "running"}
