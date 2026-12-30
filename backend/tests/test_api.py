"""
API tests on synthetic card photos with known geometry.

These pin down detection, deskewing, centering, EXIF handling and the response
contract. They do NOT say whether grades are accurate on real cards; that needs
real graded cards (see README).
"""

import base64
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main  # noqa: E402
from schemas import BatchAnalyzeResponse  # noqa: E402
from synthetic import (  # noqa: E402
    CARD_H, CARD_W, make_card, make_chrome_card, make_marble, make_photo, make_slab, place_on, to_jpeg,
)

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


@pytest.mark.parametrize("scale", [0.73, 1.0])  # 0.73: card ~365 px wide, like a phone scan sent at 640x960
@pytest.mark.parametrize("border", [8, 10, 15])  # 1.6%, 2% and 3% of the card's width: common on modern cards
def test_thin_border_is_measured(border, scale):
    photo = make_photo(make_card(left=border, right=border, top=border, bottom=border), angle=2.0)
    if scale != 1.0:
        photo = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    c = analyze(to_jpeg(photo))["centering"]
    assert c["score"] is not None, "a thin border was taken for a full-bleed card"
    expected = border * scale
    for side in ("left", "right", "top", "bottom"):
        assert abs(c[side] - expected) <= 3


def test_thin_off_center_border_is_capped():
    # make_card's 2 px outline around the art takes a pixel from each margin, so these
    # borders are 11 / 15 px (2% / 3% of the width): 58/42, mid-way in PSA 9's 55-60 band
    c = analyze(to_jpeg(make_photo(make_card(left=12, right=16, top=13, bottom=13), angle=2.0)))["centering"]
    assert c["score"] == pytest.approx(8 / 9)


def chrome_width(base, bulge):
    """Border width _side_margin reports for make_chrome_card: the median over 15-85% of
    the side of base + bulge * sin(pi * t), reached where |t - 0.5| = 0.175."""
    return base + bulge * np.sin(np.pi * 0.325)


def test_chrome_border_is_measured():
    # Border color differs by side (gold, gray, pale, dark) and drifts along each side,
    # and the frame is curved; left 18 and right 26 at the ends, 8 px deeper mid-way
    c = analyze(to_jpeg(make_photo(make_chrome_card(left=18, right=26, top=22, bottom=22), angle=2.0)))["centering"]
    assert c["score"] is not None, "a chrome border was taken for a full-bleed card"
    for side, base in (("left", 18), ("right", 26), ("top", 22), ("bottom", 22)):
        assert abs(c[side] - chrome_width(base, 8)) <= 3, side
    # 25 / 33 px: 43/57, inside PSA 9's 55-60 band
    assert c["score"] == pytest.approx(8 / 9)


def test_centered_chrome_card_scores_full_centering():
    c = analyze(to_jpeg(make_photo(make_chrome_card(), angle=-3.0)))["centering"]
    assert c["score"] == pytest.approx(1.0)


def test_soft_full_bleed_art_leaves_centering_unassessed():
    # Smooth artwork right to the edge: even and gradual like a border, but with no
    # printed inner edge, so it must not be measured as one
    rng = np.random.default_rng(5)
    blobs = rng.integers(0, 255, (CARD_H // 12, CARD_W // 12, 3)).astype(np.uint8)
    card = cv2.resize(cv2.GaussianBlur(blobs, (3, 3), 0), (CARD_W, CARD_H), interpolation=cv2.INTER_CUBIC)
    data = analyze(to_jpeg(make_photo(card, bg=230)))
    assert data["success"]
    assert data["centering"]["score"] is None
    assert "centering" in data["psa_grade"]["unassessed"]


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


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_finds_light_card_on_marble(seed):
    # A pale chrome card on light veined marble, with a shadow across the bottom: no
    # closed outline, so this relies on fitting the card's sides as lines
    photo = place_on(make_marble(seed=seed), make_chrome_card(seed=seed), angle=3.0 - 2 * seed)
    data = analyze(to_jpeg(photo))
    assert data["success"], data.get("error")
    size = data["analysis_size"]
    assert abs(size["width"] - CARD_W) <= 6 and abs(size["height"] - CARD_H) <= 6


@pytest.mark.parametrize("seed,angle", [(0, 3.0), (1, 1.0), (2, -1.0), (3, -3.0)])
def test_off_center_chrome_card_on_marble_is_measured(seed, angle):
    # Some of these are found by the faint-edge view, whose outline marble texture throws
    # off by several pixels; the line search must correct it before centering is measured
    card = make_chrome_card(left=18, right=26, top=22, bottom=22, seed=seed)
    c = analyze(to_jpeg(place_on(make_marble(seed=seed), card, angle=angle)))["centering"]
    # 5 px, not 3: place_on's shadow softens the card's bottom edge, and the bottom
    # margin reads 3-4 px wide (the same card without a shadow is within 1 px)
    for side, base in (("left", 18), ("right", 26), ("top", 22), ("bottom", 22)):
        assert abs(c[side] - chrome_width(base, 8)) <= 5, side
    assert c["score"] == pytest.approx(8 / 9)


@pytest.mark.parametrize("seed", [10, 11, 12])
def test_marble_without_a_card_is_not_taken_for_one(seed):
    data = analyze(to_jpeg(make_marble(seed=seed)))
    assert data["success"] is False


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
