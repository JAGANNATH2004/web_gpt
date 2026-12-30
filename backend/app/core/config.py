from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "WeatherGPT"
    APP_ENV: str = "development"
    DEBUG: bool = True

    JWT_SECRET_KEY: str = "dev-only-change-this-secret-in-production-weathergpt-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    DATABASE_URL: str = "sqlite:///./weathergpt.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # External API keys (used in Modules 3–5)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_FALLBACK_MODELS: str = "gemini-3.1-flash-lite,gemini-3.5-flash"
    GEMINI_TIMEOUT_MS: int = 15000
    WEATHERAPI_KEY: str = ""
    ALERT_CHECK_INTERVAL_MINUTES: int = 30
    ENABLE_SCHEDULER: bool = True
    AUTO_CREATE_TABLES: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def gemini_models_priority(self) -> list[str]:
        models = [self.GEMINI_MODEL.strip()]
        for item in self.GEMINI_FALLBACK_MODELS.split(","):
            name = item.strip()
            if name and name not in models:
                models.append(name)
        return [m for m in models if m]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
