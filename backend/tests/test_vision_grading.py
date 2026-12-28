"""
Hybrid grading: Claude's judgment of surface/edges/corners replaces the OpenCV
scores, centering stays measured, and any failure falls back to OpenCV.

A fake client stands in for the Anthropic API, so these tests are free and offline.
They check the plumbing, not whether Claude grades well; that needs run_eval.py
on real graded cards with --grader hybrid.
"""

import asyncio
import base64
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main  # noqa: E402
from services import vision_grading  # noqa: E402
from services.vision_grading import CheckAssessment, VisionAssessment, VisionGradingService  # noqa: E402
from synthetic import make_card, make_photo, make_slab, to_jpeg  # noqa: E402


def assessment(surface=9, edges=8, corners=7, surface_ok=True):
    return VisionAssessment(
        surface=CheckAssessment(assessable=surface_ok, grade=surface, reason="Faint print line near the top."),
        edges=CheckAssessment(assessable=True, grade=edges, reason="Light whitening on the left edge."),
        corners=CheckAssessment(assessable=True, grade=corners, reason="Bottom-right corner is soft."),
        summary="Clean card with a soft corner.",
    )


class FakeClient:
    """Records requests; answers with `answer`, or raises it if it is an exception."""

    def __init__(self, answer):
        self.answer, self.requests = answer, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    async def _parse(self, **kwargs):
        self.requests.append(kwargs)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def reply(parsed=None, stop_reason="end_turn"):
    return SimpleNamespace(parsed_output=parsed, stop_reason=stop_reason, model="claude-opus-5-6",
                           usage=SimpleNamespace(input_tokens=3000, output_tokens=400))


@pytest.fixture
def use_client(monkeypatch):
    def install(answer):
        fake = FakeClient(answer)
        monkeypatch.setattr(main, "vision_grading_service", VisionGradingService(client=fake))
        return fake
    return install


def run(jpeg, grader="hybrid"):
    return asyncio.run(main.run_analysis(jpeg, grader=grader))


def card_photo(**kw):
    return to_jpeg(make_photo(make_card(left=40, right=40, **kw)))


def test_hybrid_uses_vision_scores_and_measured_centering(use_client):
    fake = use_client(reply(assessment(surface=9, edges=8, corners=7)))
    opencv = run(card_photo(), grader="opencv").psa_grade
    g = run(card_photo()).psa_grade

    assert g.grader == "hybrid"
    assert g.breakdown.surface_condition == pytest.approx(8 / 9)
    assert g.breakdown.edge == pytest.approx(7 / 9)
    assert g.breakdown.corner == pytest.approx(6 / 9)
    assert g.breakdown.centering == opencv.breakdown.centering  # still the OpenCV measurement
    assert g.grade == 7  # the weakest check, corners
    assert "soft" in g.reasoning and g.check_notes["corner"] == "Bottom-right corner is soft."

    request = fake.requests[0]
    assert request["model"] == "claude-opus-5-6"
    assert request["output_format"] is VisionAssessment
    images = [b for b in request["messages"][0]["content"] if b["type"] == "image"]
    assert len(images) == 2  # the card, then the corner close-ups
    assert all(base64.b64decode(i["source"]["data"])[:2] == b"\xff\xd8" for i in images)  # JPEG
    assert "raw" in request["messages"][0]["content"][-1]["text"]


def test_slab_photo_tells_the_model_about_the_holder(use_client):
    fake = use_client(reply(assessment()))
    run(to_jpeg(make_photo(make_slab(make_card(left=40, right=40)), size=(1100, 1500))))
    assert "PSA plastic holder" in fake.requests[0]["messages"][0]["content"][-1]["text"]


def test_unjudgeable_check_is_unassessed_not_guessed(use_client):
    use_client(reply(assessment(surface_ok=False)))
    g = run(card_photo()).psa_grade
    assert g.breakdown.surface_condition is None
    assert "surface_condition" in g.unassessed


@pytest.mark.parametrize("answer, reason", [
    (anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com")), "could not reach"),
    (reply(None, stop_reason="refusal"), "refusal"),
    (reply(None, stop_reason="schema_enforcement_failed"), "schema_enforcement_failed"),
    (TypeError("Could not resolve authentication method"), "no Anthropic credentials"),
])
def test_failure_falls_back_to_opencv(use_client, answer, reason):
    use_client(answer)
    opencv = run(card_photo(), grader="opencv").psa_grade
    g = run(card_photo()).psa_grade
    assert g.grader == "opencv"
    assert g.breakdown == opencv.breakdown and g.grade == opencv.grade
    assert "Vision grading unavailable" in g.reasoning and reason in g.reasoning
    assert g.check_notes == {}


def test_usage_totals_count_calls_and_failures(use_client):
    use_client(reply(assessment()))
    run(card_photo())
    run(card_photo())
    assert main.vision_grading_service.totals == {"calls": 2, "failed": 0, "input_tokens": 6000, "output_tokens": 800}


def test_opencv_grader_never_calls_the_api(use_client):
    fake = use_client(reply(assessment()))
    g = run(card_photo(), grader="opencv").psa_grade
    assert g.grader == "opencv" and fake.requests == []


def test_unknown_grader_is_rejected():
    with pytest.raises(ValueError):
        run(card_photo(), grader="magic")


def test_grade_conversion_round_trips():
    grading = main.psa_grading_service
    assert [grading._score_to_grade(vision_grading.grade_to_score(g)) for g in range(1, 11)] == list(range(1, 11))


def test_corner_sheet_shows_each_corner():
    crop = np.zeros((700, 500, 3), np.uint8)
    crop[:20, :20] = (255, 0, 0)  # top-left red
    crop[-20:, -20:] = (0, 0, 255)  # bottom-right blue
    sheet = vision_grading.corner_sheet(crop)
    tile = vision_grading.CORNER_TILE
    assert sheet.shape == (2 * tile + 6, 2 * tile + 6, 3)
    assert tuple(sheet[5, 5]) == (255, 0, 0)
    assert tuple(sheet[-5, -5]) == (0, 0, 255)
