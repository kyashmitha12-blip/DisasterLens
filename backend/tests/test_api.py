from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main
from app.config import Settings, get_settings
from app.database import Base, get_db
from app.services.analysis import get_analysis_scheduler


@pytest.fixture
def client(monkeypatch, tmp_path):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(main, "engine", engine)

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    main.app.dependency_overrides[get_db] = override_get_db
    main.app.dependency_overrides[get_settings] = lambda: Settings(upload_dir=str(tmp_path / "private-uploads"), max_upload_mb=1)
    main.app.dependency_overrides[get_analysis_scheduler] = lambda: (lambda job_id: None)
    try:
        with TestClient(main.app) as test_client:
            yield test_client
    finally:
        main.app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def media_files(tmp_path):
    files = {}
    for extension, image_format in (("jpg", "JPEG"), ("jpeg", "JPEG"), ("png", "PNG")):
        output = BytesIO()
        Image.new("RGB", (32, 24), color=(42, 98, 130)).save(output, format=image_format)
        files[extension] = output.getvalue()

    video_path = tmp_path / "valid.mp4"
    writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"mp4v"), 5.0, (32, 24))
    if not writer.isOpened():
        pytest.skip("The installed OpenCV build has no MP4 test encoder.")
    for index in range(10):
        writer.write(np.full((24, 32, 3), index * 10, dtype=np.uint8))
    writer.release()
    files["mp4"] = video_path.read_bytes()
    return files


def test_health_reports_service_ready(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "disasterlens-api"}


def test_dashboard_returns_empty_database_state(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json() == {
        "datasets": {"value": 0}, "detections": {"value": 0}, "verification_locations": {"value": 0},
        "high_priority": {"value": 0}, "pending_alerts": {"value": 0}, "active_incident": None, "recent_activity": [],
    }


@pytest.mark.parametrize(("extension", "expected_type"), [
    ("jpg", "image/jpeg"), ("jpeg", "image/jpeg"), ("png", "image/png"), ("mp4", "video/mp4"),
])
def test_upload_accepts_decodable_media_and_creates_job(client, tmp_path, media_files, extension, expected_type):
    filename = f"evidence.{extension}"
    content = media_files[extension]
    response = client.post("/api/uploads", files={"file": (filename, content, "application/octet-stream")})
    assert response.status_code == 201, response.text
    upload = response.json()
    assert upload["media_type"] == expected_type
    assert upload["size_bytes"] == len(content)
    assert upload["analysis_job"]["status"] == "queued"
    stored = tmp_path / "private-uploads" / f"{upload['file_id']}.{extension}"
    assert stored.read_bytes() == content

    analysis = client.get(f"/api/uploads/{upload['file_id']}/analysis")
    assert analysis.status_code == 200
    assert analysis.json()["job_status"] == "queued"
    assert analysis.json()["detections"] == []
    assert analysis.json()["media_width"] == 32
    assert analysis.json()["media_height"] == 24


def test_upload_rejects_unsupported_extension(client):
    response = client.post("/api/uploads", files={"file": ("map.gif", b"GIF89a", "image/gif")})
    assert response.status_code == 415
    assert "Supported formats" in response.json()["detail"]


def test_upload_rejects_empty_file(client):
    response = client.post("/api/uploads", files={"file": ("empty.png", b"", "image/png")})
    assert response.status_code == 400
    assert response.json()["detail"] == "The selected file is empty."


def test_upload_rejects_invalid_signature(client):
    response = client.post("/api/uploads", files={"file": ("not-an-image.png", b"plain text", "image/png")})
    assert response.status_code == 400
    assert "does not match" in response.json()["detail"]


def test_upload_rejects_corrupt_image_after_decode(client, tmp_path):
    response = client.post("/api/uploads", files={"file": ("corrupt.png", b"\x89PNG\r\n\x1a\nnot-a-png", "image/png")})
    assert response.status_code == 400
    assert "damaged" in response.json()["detail"]
    assert not list((tmp_path / "private-uploads").glob("*"))


def test_upload_rejects_image_format_extension_mismatch(client):
    output = BytesIO()
    Image.new("RGB", (5, 5)).save(output, format="JPEG")
    response = client.post("/api/uploads", files={"file": ("wrong.png", output.getvalue(), "image/png")})
    assert response.status_code == 400


def test_upload_rejects_invalid_mp4_content(client):
    response = client.post("/api/uploads", files={"file": ("broken.mp4", b"\x00\x00\x00\x18ftypisomnot-a-video", "video/mp4")})
    assert response.status_code == 400
    assert "corrupted" in response.json()["detail"]


def test_upload_enforces_server_size_limit(client, tmp_path):
    content = b"\x89PNG\r\n\x1a\n" + b"x" * (1024 * 1024)
    response = client.post("/api/uploads", files={"file": ("large.png", content, "image/png")})
    assert response.status_code == 413
    assert not list((tmp_path / "private-uploads").glob("*"))


def test_upload_storage_cannot_target_public_frontend(client):
    public_dir = Path(__file__).resolve().parents[2] / "frontend" / "public"
    main.app.dependency_overrides[get_settings] = lambda: Settings(upload_dir=str(public_dir))
    output = BytesIO()
    Image.new("RGB", (4, 4)).save(output, format="PNG")
    response = client.post("/api/uploads", files={"file": ("scene.png", output.getvalue(), "image/png")})
    assert response.status_code == 500
    assert "outside the public frontend" in response.json()["detail"]


def test_upload_ids_are_unique_and_paths_do_not_use_filename(client, tmp_path, media_files):
    responses = [client.post("/api/uploads", files={"file": ("..\\..\\same.png", media_files["png"], "image/png")}) for _ in range(2)]
    assert all(response.status_code == 201 for response in responses)
    first, second = (response.json() for response in responses)
    assert first["file_id"] != second["file_id"]
    assert first["filename"] == "same.png"
    stored_files = list((tmp_path / "private-uploads").glob("*"))
    assert len(stored_files) == 2
    assert all(path.parent == tmp_path / "private-uploads" for path in stored_files)


def test_missing_analysis_record_is_not_found(client):
    assert client.get("/api/uploads/missing/analysis").status_code == 404
