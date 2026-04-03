from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # App
    APP_NAME: str = "BetMarket API"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # Security
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    ALGORITHM: str = "HS256"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://betmarket:betmarket@localhost:5432/betmarket"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Stripe
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRICE_PRO: str = ""        # $39/mo
    STRIPE_PRICE_INSTITUTIONAL: str = ""  # $299/mo

    # Kalshi API (RSA key authentication)
    KALSHI_KEY_ID: str = ""                    # Key ID (UUID from Kalshi dashboard)
    KALSHI_PRIVATE_KEY_PATH: str = ""          # Path to PEM file
    KALSHI_API_BASE_URL: str = "https://api.elections.kalshi.com/trade-api/v2"

    # Polymarket
    POLYMARKET_CLOB_URL: str = "https://clob.polymarket.com"
    POLYMARKET_GAMMA_URL: str = "https://gamma-api.polymarket.com"

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "https://betmarket.io"]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
