from functools import lru_cache
import sqlite3
from datetime import datetime, timezone

from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from .config import get_settings


def initialize_database() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                pages INTEGER NOT NULL,
                chunks INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL
            )
            """
        )


def list_documents() -> list[dict[str, str | int]]:
    settings = get_settings()
    with sqlite3.connect(settings.database_path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT id, filename, pages, chunks, uploaded_at FROM documents ORDER BY uploaded_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_document(document_id: str) -> dict[str, str | int] | None:
    settings = get_settings()
    with sqlite3.connect(settings.database_path) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT id, filename, file_path, pages, chunks, uploaded_at FROM documents WHERE id = ?",
            (document_id,),
        ).fetchone()
    return dict(row) if row else None


def save_document(
    document_id: str, filename: str, file_path: str, pages: int, chunks: int
) -> str:
    settings = get_settings()
    uploaded_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute(
            """
            INSERT INTO documents (id, filename, file_path, pages, chunks, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                filename,
                file_path,
                pages,
                chunks,
                uploaded_at,
            ),
        )
    return uploaded_at


def delete_document_record(document_id: str) -> str | None:
    settings = get_settings()
    with sqlite3.connect(settings.database_path) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT file_path FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
        if row is None:
            return None
        connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    return str(row["file_path"])


@lru_cache
def get_vector_store() -> Chroma:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    return Chroma(
        collection_name="another_brain_documents",
        embedding_function=GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,
            api_key=settings.gemini_api_key,
        ),
        persist_directory=str(settings.chroma_path),
    )
