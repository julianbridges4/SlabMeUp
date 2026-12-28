"""
API tests on synthetic card photos with known geometry.

These pin down detection, deskewing, centering, EXIF handling and the response
contract. They do NOT say whether grades are accurate on real cards; that needs
real graded cards (see README).
"""

import base64
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main  # noqa: E402
from schemas import BatchAnalyzeResponse  # noqa: E402
from synthetic import CARD_H, CARD_W, make_card, make_photo, make_slab, to_jpeg  # noqa: E402

client = TestClient(main.app)


def analyze(jpeg: bytes, path="/api/batch-analyze"):
    response = client.post(path, files={"file": ("card.jpg", jpeg, "image/jpeg")})
    assert response.status_code == 200, response.text
    return response.json()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


@pytest.mark.parametrize("angle", [0.0, 4.0, -12.0])
def test_detects_and_deskews_card(angle):
    data = analyze(to_jpeg(make_photo(make_card(), angle=angle)))
    assert data["success"]
    size = data["analysis_size"]
    assert abs(size["width"] - CARD_W) <= 6 and abs(size["height"] - CARD_H) <= 6
    assert abs(abs(data["detection"]["tilt_angle"]) - abs(angle)) <= 1.5


def test_response_matches_contract():
    data = analyze(to_jpeg(make_photo(make_card())))
    BatchAnalyzeResponse.model_validate(data)
    # Fields the app's defect viewer reads
    assert "scratch_coords" in data["surface_condition"]
    assert "crease_coords" in data["surface_condition"]
    assert data["centering"]["h_centering"] is not None
    assert data["centering"]["v_centering"] is not None
    base64.b64decode(data["centered_crop"])


def test_measures_off_center_border():
    # True borders: left 30, right 50, top 40, bottom 40 -> 62.5/37.5 left-right
    data = analyze(to_jpeg(make_photo(make_card(left=30, right=50, top=40, bottom=40))))
    c = data["centering"]
    assert abs(c["left"] - 30) <= 4 and abs(c["right"] - 50) <= 4
    assert abs(c["top"] - 40) <= 4 and abs(c["bottom"] - 40) <= 4
    assert data["psa_grade"]["breakdown"]["centering"] == pytest.approx(7 / 9)  # capped at PSA 8
    assert data["psa_grade"]["grade"] <= 8


def test_well_centered_card_scores_full_centering():
    data = analyze(to_jpeg(make_photo(make_card(left=40, right=40, top=40, bottom=40))))
    assert data["centering"]["score"] == pytest.approx(1.0)


def test_exif_rotation_is_applied():
    # Pixels stored rotated 90 degrees counter-clockwise; orientation 6 says "rotate clockwise to view"
    photo = np.rot90(make_photo(make_card(left=30, right=50))).copy()
    c = analyze(to_jpeg(photo, exif_orientation=6))["centering"]
    assert c["left"] < c["right"]


@pytest.mark.parametrize("angle", [0.0, 4.0, -10.0])
def test_finds_card_inside_psa_slab(angle):
    # The slab (0.605) and the plastic below its label (~0.72) must not be taken for the card
    photo = make_photo(make_slab(make_card(left=30, right=50)), size=(1100, 1500), angle=angle)
    data = analyze(to_jpeg(photo))
    size = data["analysis_size"]
    assert abs(size["width"] - CARD_W) <= 8 and abs(size["height"] - CARD_H) <= 8
    c = data["centering"]
    assert abs(c["left"] - 30) <= 5 and abs(c["right"] - 50) <= 5


def test_no_card_is_reported_not_guessed():
    data = analyze(to_jpeg(np.full((1200, 900, 3), 55, np.uint8)))
    assert data["success"] is False
    assert "No card" in data["error"]


def test_full_bleed_card_leaves_centering_unassessed():
    rng = np.random.default_rng(3)
    card = rng.integers(0, 255, (CARD_H, CARD_W, 3), dtype=np.uint8)  # artwork right to the edge
    card[:, :, :] = (card // 64) * 64 + 20
    data = analyze(to_jpeg(make_photo(card, bg=230)))
    assert data["success"]
    assert data["centering"]["score"] is None
    assert "centering" in data["psa_grade"]["unassessed"]


def test_native_data_uri_upload():
    jpeg = to_jpeg(make_photo(make_card()))
    data_uri = b"data:image/jpeg;base64," + base64.b64encode(jpeg)
    assert analyze(data_uri)["success"]


def test_estimate_grade_endpoint():
    data = analyze(to_jpeg(make_photo(make_card())), path="/api/estimate-grade")
    assert data["success"]
    assert 1 <= data["grade"] <= 10


def test_unreadable_upload_is_a_client_error():
    response = client.post("/api/batch-analyze", files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert response.status_code == 400
