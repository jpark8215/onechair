from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    ENCRYPTION_KEY: str
    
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
    
    # Twilio (optional platform-level defaults)
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_MESSAGING_SERVICE_SID: Optional[str] = None
    
    # Redis
    REDIS_URL: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
