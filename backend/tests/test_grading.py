import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.psa_grading import PSAGradingService  # noqa: E402

grader = PSAGradingService()


def grade(surface=1.0, centering=1.0, edge=1.0, corner=1.0):
    return grader.calculate_grade({
        "surface_condition": {"condition_score": surface, "damage_percentage": 0},
        "centering": {"score": centering},
        "edge_corner": {"edge_score": edge, "corner_score": corner},
        "detection": {"confidence": 1.0},
    })


@pytest.mark.parametrize("value, label", [
    (1, "PR"), (2, "GOOD"), (3, "VG"), (4, "VG-EX"), (5, "EX"),
    (6, "EX-MT"), (7, "NM"), (8, "NM-MT"), (9, "MINT"), (10, "GEM-MT"),
])
def test_psa_labels(value, label):
    assert grader._get_grade_label(value) == label


def test_weakest_attribute_caps_the_grade():
    assert grade(centering=7 / 9)["grade"] == 8


def test_unmeasured_attribute_is_left_out_not_guessed():
    result = grade(centering=None)
    assert result["grade"] == 10  # not dragged to ~5 by a 0.5 placeholder
    assert result["unassessed"] == ["centering"]
    assert result["breakdown"]["centering"] is None
    assert "Could not assess" in result["reasoning"]


def test_unmeasured_attribute_lowers_confidence():
    assert grade(centering=None)["confidence"] < grade()["confidence"]
