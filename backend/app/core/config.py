from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    DEFAULT_TIMEZONE: str = "America/Chicago"
    ENCRYPTION_KEY: str

    # Google AI Studio / Gemini
    GOOGLE_AI_STUDIO_API_KEY: str
    GEMINI_MODEL: str = "gemini-1.5-pro"

    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str
    GOOGLE_WEBHOOK_VERIFICATION_TOKEN: Optional[str] = None

    # Supabase
    SUPABASE_URL: str
    SUPABASE_SERVICE_ROLE_KEY: str
    DATABASE_URL: str
    SUPABASE_ANON_KEY: str

    # Stripe Connect (platform-level)
    STRIPE_CLIENT_ID: str
    STRIPE_PLATFORM_SECRET_KEY: str
    STRIPE_WEBHOOK_SECRET: str
    PLATFORM_FEE_PERCENT: float = 0.10

    # Resend (email notifications — placeholder, optional for dev)
    RESEND_API_KEY: Optional[str] = None
    EMAIL_FROM: str = "bookings@onechair.app"

    # Refund Policy (in hours before appointment)
    REFUND_FULL_HOURS: int = 48  # Full refund if cancelled >= 48 hours before
    REFUND_PARTIAL_HOURS: int = 24  # Partial refund if cancelled 24-48 hours before
    REFUND_PARTIAL_PERCENT: float = 0.5  # 50% refund for partial refund

    # Working Hours (in stylist's timezone)
    WORKING_HOURS_START: int = 9  # 9 AM
    WORKING_HOURS_END: int = 21  # 9 PM (21:00)

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()


def validate_settings():
    required = [
        "ENCRYPTION_KEY",
        "GOOGLE_AI_STUDIO_API_KEY",
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GOOGLE_REDIRECT_URI",
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "DATABASE_URL",
        "SUPABASE_ANON_KEY",
        "STRIPE_CLIENT_ID",
        "STRIPE_PLATFORM_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
    ]

    missing = [s for s in required if not getattr(settings, s, None)]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")

    return True
