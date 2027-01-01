from contextlib import asynccontextmanager
import logging
from pathlib import Path
import re
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

from .config import get_settings
from .documents import SUPPORTED_EXTENSIONS, load_document
from .rag import ChatHistoryItem, build_rag_graph
from .storage import (
    delete_document_record,
    get_document,
    get_vector_store,
    initialize_database,
    list_documents,
    save_document,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Another Brain API", version="1.0.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    document_ids: list[str] = Field(min_length=1, max_length=100)
    history: list[ChatHistoryItem] = Field(default_factory=list, max_length=10)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("Question cannot be empty.")
        return question


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict[str, str | int | None]]


@app.get("/api/health")
def health() -> dict[str, bool | str]:
    return {
        "status": "ok",
        "gemini_configured": bool(get_settings().gemini_api_key),
    }


@app.get("/api/documents")
def documents() -> list[dict[str, str | int]]:
    return list_documents()


def _ensure_gemini_configured() -> None:
    if not get_settings().gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Add GEMINI_API_KEY to backend/.env and restart the API to upload and chat.",
        )


def _safe_filename(filename: str) -> str:
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    safe = re.sub(r"[^A-Za-z0-9._ ()-]", "_", basename).strip(" .")
    return safe[:180] or "document"


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)) -> dict[str, str | int]:
    _ensure_gemini_configured()
    filename = _safe_filename(file.filename or "document")
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Upload one of: {supported}.",
        )

    document_id = str(uuid.uuid4())
    saved_path = get_settings().uploads_dir / f"{document_id}{extension}"
    limit = get_settings().max_upload_mb * 1024 * 1024
    size = 0
    vector_store = None
    try:
        with saved_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the {get_settings().max_upload_mb} MB upload limit.",
                    )
                destination.write(chunk)
        try:
            pages = await run_in_threadpool(load_document, saved_path, filename)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except Exception as error:
            logger.info("Could not parse uploaded document %s", filename, exc_info=True)
            raise HTTPException(
                status_code=422,
                detail="This file could not be parsed. Check that it is not corrupt and contains readable text.",
            ) from error
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1200, chunk_overlap=180, add_start_index=True
        )
        chunks = splitter.split_documents(pages)
        for chunk in chunks:
            chunk.metadata["document_id"] = document_id
        vector_store = await run_in_threadpool(get_vector_store)
        await run_in_threadpool(vector_store.add_documents, chunks)
        uploaded_at = save_document(
            document_id, filename, str(saved_path), len(pages), len(chunks)
        )
        return {
            "id": document_id,
            "filename": filename,
            "pages": len(pages) if extension == ".pdf" else 0,
            "chunks": len(chunks),
            "uploaded_at": uploaded_at,
        }
    except HTTPException:
        saved_path.unlink(missing_ok=True)
        raise
    except ValueError as error:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Could not index uploaded document %s", filename)
        if vector_store is not None:
            try:
                await run_in_threadpool(
                    vector_store.delete, where={"document_id": document_id}
                )
            except Exception:
                logger.exception("Could not clean up partial index for %s", filename)
        saved_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=502,
            detail="The document could not be indexed. Check the Gemini API key, quota, and file contents.",
        ) from error
    finally:
        await file.close()


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: str) -> dict[str, bool]:
    record = get_document(document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        get_vector_store().delete(where={"document_id": document_id})
        file_path = delete_document_record(document_id)
        if file_path:
            Path(file_path).unlink(missing_ok=True)
    except Exception as error:
        logger.exception("Could not delete document %s", document_id)
        raise HTTPException(status_code=500, detail="The document could not be removed.") from error
    return {"deleted": True}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    _ensure_gemini_configured()
    records = {str(item["id"]): item for item in list_documents()}
    missing = [document_id for document_id in request.document_ids if document_id not in records]
    if missing:
        raise HTTPException(status_code=404, detail="One or more selected documents no longer exist.")

    try:
        result = build_rag_graph().invoke(
            {
                "question": request.question.strip(),
                "document_ids": request.document_ids,
                "history": request.history,
                "retrieved": [],
                "answer": "",
            }
        )
    except Exception as error:
        logger.exception("Gemini RAG request failed")
        raise HTTPException(
            status_code=502,
            detail="I couldn't complete that answer. Check your Gemini API key and quota, then try again.",
        ) from error

    sources: list[dict[str, str | int | None]] = []
    seen: set[tuple[str, int | None, str | None]] = set()
    for document in result["retrieved"]:
        filename = str(document.metadata.get("source", "Unknown document"))
        page = document.metadata.get("page")
        section = document.metadata.get("section")
        key = (
            filename,
            page if isinstance(page, int) else None,
            section if isinstance(section, str) else None,
        )
        if key in seen:
            continue
        seen.add(key)
        sources.append(
            {
                "filename": filename,
                "page": page if isinstance(page, int) else None,
                "section": section if isinstance(section, str) else None,
                "excerpt": document.page_content[:280].strip(),
            }
        )
    return ChatResponse(answer=result["answer"], sources=sources)
