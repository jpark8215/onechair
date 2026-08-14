from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
import logging
from app.core.config import settings, validate_settings
from app.api.health import router as health_router
from app.api.conversations import router as conversations_router
from app.api.google_auth import router as google_auth_router
from app.api.calendar import router as calendar_router
from app.api.stripe_auth import router as stripe_auth_router
from app.api.payments import router as payments_router
from app.api.stripe_webhooks import router as stripe_webhooks_router
from app.api.appointments import router as appointments_router
from app.api.stylists import router as stylists_router
from app.api.frontend import router as frontend_router
from app.api.auth import router as auth_router
from app.api.book import router as book_router
from app.api.booking_confirm import router as booking_confirm_router
from app.api.calendar_webhooks import router as calendar_webhooks_router
from app.services.calendar_sync_service import calendar_sync_service

validate_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan events."""
    # Startup
    logger = logging.getLogger(__name__)
    logger.info("Running initial calendar sync...")
    try:
        await calendar_sync_service.sync_all_stylists()
        logger.info("Initial calendar sync completed")
    except Exception as e:
        logger.error(f"Failed to run initial calendar sync: {e}", exc_info=True)
    
    # Start background sync service
    logger.info("Starting calendar sync service...")
    try:
        await calendar_sync_service.start()
        logger.info("Calendar sync service started successfully (5-minute interval)")
    except Exception as e:
        logger.error(f"Failed to start calendar sync service: {e}", exc_info=True)
    
    yield
    
    # Shutdown
    logger.info("Stopping calendar sync service...")
    try:
        await calendar_sync_service.stop()
        logger.info("Calendar sync service stopped successfully")
    except Exception as e:
        logger.error(f"Failed to stop calendar sync service: {e}", exc_info=True)

app = FastAPI(
    title="OneChair API",
    description="AI-powered web booking for stylists",
    version="0.2.0",
    lifespan=lifespan
)

templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

from app.api.frontend import set_templates
from app.api.book import set_templates as set_book_templates
set_templates(templates)
set_book_templates(templates)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # booking page is public; restrict to FRONTEND_URL in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/health", tags=["health"])
app.include_router(conversations_router, prefix="/api", tags=["conversations"])
app.include_router(google_auth_router, prefix="/api", tags=["google_auth"])
app.include_router(calendar_router, prefix="/api", tags=["calendar"])
app.include_router(stripe_auth_router, prefix="/api", tags=["stripe_auth"])
app.include_router(payments_router, prefix="/api", tags=["payments"])
app.include_router(stripe_webhooks_router, prefix="/api", tags=["stripe_webhooks"])
app.include_router(appointments_router, prefix="/api", tags=["appointments"])
app.include_router(stylists_router, prefix="/api", tags=["stylists"])
app.include_router(auth_router, prefix="/api", tags=["auth"])
app.include_router(book_router, tags=["book"])  # public, no /api prefix
app.include_router(booking_confirm_router, prefix="/api", tags=["booking_confirm"])  # use /api prefix for API calls
app.include_router(frontend_router, tags=["frontend"])
app.include_router(calendar_webhooks_router, prefix="/api", tags=["calendar_webhooks"])


@app.get("/")
async def root(request: Request):
    return RedirectResponse(url="/login", status_code=302)
