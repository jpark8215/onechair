from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    ENCRYPTION_KEY: str
    JWT_SECRET_KEY: str
    
    # Google AI Studio / Gemini
    GOOGLE_AI_STUDIO_API_KEY: str
    GEMINI_MODEL: str = "gemini-1.5-pro"
    
    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str
    
    
    # Supabase
    SUPABASE_URL: str
    SUPABASE_SERVICE_ROLE_KEY: str
    DATABASE_URL: str
    SUPABASE_ANON_KEY: str
    
    # Stripe Connect (platform-level)
    STRIPE_CLIENT_ID: str
    STRIPE_PLATFORM_SECRET_KEY: str
    STRIPE_WEBHOOK_SECRET: str
    PLATFORM_FEE_PERCENT: float = 0.10  # 10% platform fee
    
    # Twilio (optional platform-level defaults)
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_MESSAGING_SERVICE_SID: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()

# Validate critical settings at startup
def validate_settings():
    """Validate that all required settings are present."""
    required_settings = [
        "ENCRYPTION_KEY",
        "JWT_SECRET_KEY",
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
    
    missing = []
    for setting in required_settings:
        value = getattr(settings, setting, None)
        if not value:
            missing.append(setting)
    
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
    
    # Validate encryption keys are different
    if settings.ENCRYPTION_KEY == settings.JWT_SECRET_KEY:
        raise ValueError("ENCRYPTION_KEY and JWT_SECRET_KEY must be different for security")
    
    return True
