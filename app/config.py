import os

from pathlib import Path
from functools import lru_cache
from dotenv import load_dotenv
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


class Settings(BaseSettings):

    # Application
    app_name: str = "Shramii Voice Agent"
    app_env: str = "development"

    # PostgreSQL
    database_url: SecretStr

    # MongoDB
    mongodb_uri: SecretStr
    mongodb_database: str = "shramii"

    # Gemini
    google_api_key: SecretStr
    llm_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "models/gemini-embedding-001"

    # LangSmith
    langsmith_tracing: bool = True
    langsmith_api_key: SecretStr
    langsmith_project: str = "shramii-voice-agent"
    langsmith_endpoint: str

    # RAG
    faiss_index_path: Path = BASE_DIR / "data/faiss_index"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
