from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    max_upload_mb: int = Field(default=50, ge=1, le=500)
    frontend_origin: str = "http://localhost:5173"

    @property
    def data_dir(self) -> Path:
        return BACKEND_DIR / "data"

    @property
    def uploads_dir(self) -> Path:
        return BACKEND_DIR / "uploads"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "documents.sqlite3"

    @property
    def chroma_path(self) -> Path:
        return self.data_dir / "chroma"


@lru_cache
def get_settings() -> Settings:
    return Settings()
