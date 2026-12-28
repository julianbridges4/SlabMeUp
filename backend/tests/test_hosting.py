"""The settings a hosted backend relies on: API key, upload cap, CORS, health check."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main  # noqa: E402
from synthetic import make_card, make_photo, to_jpeg  # noqa: E402

client = TestClient(main.app)
PHOTO = to_jpeg(make_photo(make_card(left=40, right=40)))


def post(headers=None, body=PHOTO, path="/api/batch-analyze"):
    return client.post(path, files={"file": ("card.jpg", body, "image/jpeg")}, headers=headers or {})


def test_no_key_configured_means_open(monkeypatch):
    monkeypatch.setattr(main, "API_KEY", "")
    assert post().status_code == 200


def test_api_key_required_when_configured(monkeypatch):
    monkeypatch.setattr(main, "API_KEY", "s3cret")
    assert post().status_code == 401
    assert post({"X-API-Key": "wrong"}).status_code == 401
    assert post({"X-API-Key": "s3cret"}).status_code == 200
    assert post(path="/api/detect-card").status_code == 401  # every /api/ route, not just one


def test_health_needs_no_key(monkeypatch):
    monkeypatch.setattr(main, "API_KEY", "s3cret")
    response = client.get("/health")
    assert response.status_code == 200 and response.json() == {"status": "healthy"}


def test_oversized_upload_is_refused(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 1000)
    response = post()
    assert response.status_code == 413 and "larger than" in response.json()["detail"]


def test_cors_preflight_is_answered_without_a_key(monkeypatch):
    # Browsers send the preflight without custom headers; it must not be rejected
    monkeypatch.setattr(main, "API_KEY", "s3cret")
    response = client.options("/api/batch-analyze", headers={
        "Origin": "http://localhost:8081",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "x-api-key",
    })
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") in ("*", "http://localhost:8081")
