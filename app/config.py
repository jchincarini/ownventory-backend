"""Application configuration using Pydantic Settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Supabase
    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str

    # JWT
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60
    jwt_refresh_expiration_days: int = 30

    # Stripe
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_price_pro_monthly: str
    stripe_price_pro_yearly: str

    # Storage
    storage_bucket_images: str = "inventory-images"

    # App URLs
    app_url: str = "https://ownventory.app"
    api_url: str = "https://api.ownventory.app"

    # Receipt OCR
    receipt_ocr_provider: str = "none"
    google_vision_api_key: str | None = None
    extractapi_key: str | None = None
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    # Environment
    environment: str = "development"
    debug: bool = False


# Global settings instance
settings = Settings()
