from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import main


def test_health_and_upload_explain_missing_gemini_key(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="", uploads_dir=tmp_path, max_upload_mb=50),
    )
    monkeypatch.setattr(main, "initialize_database", lambda: None)

    with TestClient(main.app) as client:
        health = client.get("/api/health")
        upload = client.post(
            "/api/documents",
            files={"file": ("notes.txt", b"Hello from a document.", "text/plain")},
        )

    assert health.json() == {"status": "ok", "gemini_configured": False}
    assert upload.status_code == 503
    assert "GEMINI_API_KEY" in upload.json()["detail"]


def test_upload_rejects_unsupported_file_type(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="test-key", uploads_dir=tmp_path, max_upload_mb=50),
    )
    monkeypatch.setattr(main, "initialize_database", lambda: None)

    with TestClient(main.app) as client:
        response = client.post(
            "/api/documents",
            files={"file": ("notes.rtf", b"Unsupported", "application/rtf")},
        )

    assert response.status_code == 415
    assert ".pdf" in response.json()["detail"]


def test_chat_rejects_whitespace_question() -> None:
    with TestClient(main.app) as client:
        response = client.post(
            "/api/chat",
            json={"question": "   ", "document_ids": ["some-document"]},
        )

    assert response.status_code == 422
