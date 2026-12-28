"""The accuracy tool runs end to end and reports what it should."""

import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_eval  # noqa: E402
from synthetic import make_card, make_photo, make_slab, to_jpeg  # noqa: E402


def write_dataset(folder: Path):
    (folder / "raw.jpg").write_bytes(to_jpeg(make_photo(make_card(left=30, right=50))))
    (folder / "slab.jpg").write_bytes(to_jpeg(make_photo(make_slab(make_card(left=30, right=50)), size=(1100, 1500))))
    (folder / "empty.jpg").write_bytes(to_jpeg(np.full((1200, 900, 3), 55, np.uint8)))
    with open(folder / "labels.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "grade", "notes"])
        w.writerows([["raw.jpg", 8, ""], ["slab.jpg", 8.5, "half grade"], ["empty.jpg", 7, ""],
                     ["missing.jpg", 9, ""], ["raw.jpg", "ten", ""]])


def test_eval_end_to_end(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out"
    data.mkdir()
    write_dataset(data)

    run_eval.run(data, out)

    summary = (out / "summary.md").read_text(encoding="utf-8")
    assert "3 cards, 2 analyzed" in summary  # bad rows skipped, empty photo not analyzed
    assert "## Not analyzed" in summary and "empty.jpg" in summary
    with open(out / "results.csv", newline="", encoding="utf-8") as f:
        rows = {r["file"]: r for r in csv.DictReader(f)}
    assert rows["raw.jpg"]["ai_grade"] == "8"
    assert rows["slab.jpg"]["true_grade"] == "8.5"
    assert rows["empty.jpg"]["not_analyzed_reason"]
    assert {p.name for p in (out / "review").iterdir()} == {"raw.jpg", "slab.jpg", "empty.jpg"}


def test_card_edge_is_not_a_surface_defect():
    # A clean, perfectly centered card straight on: its own edge used to count as two creases
    import asyncio

    import main

    result = asyncio.run(main.run_analysis(to_jpeg(make_photo(make_card(40, 40, 40, 40), angle=0))))
    w, h = result.analysis_size.width, result.analysis_size.height
    for d in result.surface_condition.scratch_coords + result.surface_condition.crease_coords:
        assert 0.04 * w <= d.x <= 0.96 * w and 0.04 * h <= d.y <= 0.96 * h
