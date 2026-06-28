from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    ENCRYPTION_KEY: str
    
    # Google Cloud / Gemini
    GOOGLE_CLOUD_PROJECT: str
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-pro"
    
    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str
    
    # Google Maps
    GOOGLE_MAPS_API_KEY: str
    
    # Supabase
    SUPABASE_URL: str
    SUPABASE_SERVICE_ROLE_KEY: str
    DATABASE_URL: str
    SUPABASE_ANON_KEY: str
    
    # Stripe
    STRIPE_SECRET_KEY: str
    STRIPE_WEBHOOK_SECRET: str
    STRIPE_CLIENT_ID: str
    STRIPE_PUBLISHABLE_KEY: str
    
    # Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_MESSAGING_SERVICE_SID: str
    
    # Redis
    REDIS_URL: Optional[str] = None
    
    # Cloud Run
    CLOUD_RUN_PROJECT_ID: Optional[str] = None
    CLOUD_RUN_REGION: Optional[str] = "us-central1"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
