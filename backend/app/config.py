from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./data/app.db"
    secret_key: str = "dev-secret-change-me"
    access_token_minutes: int = 60 * 12
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 50
    cors_origins: str = "http://localhost:3000"

    llm_provider: str = "auto"  # auto | gemini | openrouter | groq | ollama | anthropic
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = ""  # e.g. http://localhost:11434
    llm_model: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openrouter_model: str = "google/gemma-3-27b-it:free"
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_model: str = "qwen2.5vl:7b"
    anthropic_model: str = "claude-sonnet-5-5"
    ocr_dpi: int = 170

    grading_runs: int = 3
    review_threshold: float = 0.8
    spread_zero_at: float = 0.4  # run-to-run spread of 40% of max marks => consistency 0
    auto_accept: bool = True

    celery_broker_url: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
