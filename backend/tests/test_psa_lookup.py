"""psa_lookup fills labels.csv from cert numbers. PSA is never called: fetch is faked.

PSA's docs don't show the response fields, so the fake answers use the commonly
seen shape ({"PSACert": {"CardGrade": "NM-MT 8", ...}}); parsing searches for the
keys anywhere in the answer rather than relying on that exact nesting.
"""

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

import psa_lookup  # noqa: E402

ANSWERS = {
    "11111111": {"PSACert": {"CertNumber": "11111111", "Year": "1986", "Brand": "FLEER", "Subject": "MICHAEL JORDAN",
                             "CardNumber": "57", "CardGrade": "NM-MT 8"},
                 "IsValidRequest": True, "ServerMessage": "Request successful"},
    "22222222": {"PSACert": {"CardGrade": "NM-MT+ 8.5", "Subject": "KEN GRIFFEY JR."},
                 "IsValidRequest": True, "ServerMessage": "Request successful"},
    "33333333": {"PSACert": {"CardGrade": "EX-MT 6 (OC)", "Subject": "TEST"},
                 "IsValidRequest": True, "ServerMessage": "Request successful"},
    "44444444": {"PSACert": {"CardGrade": "AUTHENTIC"}, "IsValidRequest": True, "ServerMessage": "Request successful"},
    "55555555": {"IsValidRequest": True, "ServerMessage": "No data found"},
}


def write_labels(folder: Path, rows):
    with open(folder / "labels.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "cert", "grade", "notes"])
        w.writerows(rows)


def read_labels(folder: Path):
    with open(folder / "labels.csv", newline="", encoding="utf-8") as f:
        return {r["file"]: r for r in csv.DictReader(f)}


def test_fills_grades_card_and_qualifiers(tmp_path):
    write_labels(tmp_path, [
        ["jordan.jpg", "1111-1111", "", ""],   # punctuation in cert is fine
        ["griffey.jpg", "22222222", "", "in slab"],
        ["oc.jpg", "33333333", "", ""],
        ["auth.jpg", "44444444", "", ""],      # no numeric grade: left for the user
        ["typo.jpg", "55555555", "", ""],      # unknown cert: left for the user
        ["typed.jpg", "", "7", ""],            # no cert: untouched
        ["done.jpg", "11111111", "9", ""],     # already graded: untouched
    ])
    calls = []

    def fake_fetch(cert, token):
        calls.append(cert)
        return ANSWERS[cert]

    filled = psa_lookup.lookup_all(tmp_path, "token", fetch=fake_fetch, pause=0)

    rows = read_labels(tmp_path)
    assert filled == 3
    assert rows["jordan.jpg"]["grade"] == "8"
    assert rows["jordan.jpg"]["cert"] == "11111111"
    assert rows["jordan.jpg"]["card"] == "1986 FLEER MICHAEL JORDAN #57"
    assert rows["griffey.jpg"]["grade"] == "8.5"
    assert rows["griffey.jpg"]["notes"] == "in slab"
    assert rows["oc.jpg"]["grade"] == "6"
    assert "PSA OC (off-center)" in rows["oc.jpg"]["notes"]
    assert rows["auth.jpg"]["grade"] == ""
    assert rows["typo.jpg"]["grade"] == ""
    assert rows["done.jpg"]["grade"] == "9"
    assert (tmp_path / "labels.csv.bak").exists()
    assert sorted(calls) == ["11111111", "22222222", "33333333", "44444444", "55555555"]


def test_cache_means_each_cert_is_fetched_once(tmp_path):
    write_labels(tmp_path, [["a.jpg", "11111111", "", ""]])
    psa_lookup.lookup_all(tmp_path, "t", fetch=lambda c, t: ANSWERS[c], pause=0)

    write_labels(tmp_path, [["a.jpg", "11111111", "", ""]])  # grade cleared again

    def must_not_fetch(cert, token):
        raise AssertionError("fetched a cached cert")

    assert psa_lookup.lookup_all(tmp_path, "t", fetch=must_not_fetch, pause=0) == 1


def test_dry_run_writes_nothing(tmp_path):
    write_labels(tmp_path, [["a.jpg", "11111111", "", ""]])
    before = (tmp_path / "labels.csv").read_text()
    psa_lookup.lookup_all(tmp_path, "t", dry_run=True, fetch=lambda c, t: ANSWERS[c], pause=0)
    assert (tmp_path / "labels.csv").read_text() == before
    assert not (tmp_path / "labels.csv.bak").exists()


def test_refused_access_stops_without_writing(tmp_path, capsys):
    write_labels(tmp_path, [["a.jpg", "11111111", "", ""], ["b.jpg", "22222222", "", ""]])
    calls = []

    def refused(cert, token):
        calls.append(cert)
        raise psa_lookup.LookupError_(psa_lookup.ACCESS_NOT_APPROVED)

    assert psa_lookup.lookup_all(tmp_path, "t", fetch=refused, pause=0) == 0
    assert calls == ["11111111"]  # stops after the first refusal
    assert "approved" in capsys.readouterr().out
    assert read_labels(tmp_path)["a.jpg"]["grade"] == ""


@pytest.mark.parametrize("answer", [
    {"IsValidRequest": False, "ServerMessage": "Invalid CertNo"},
    {"PSACert": {"CardGrade": "GEM MT 12"}},
])
def test_unusable_answers_are_errors(answer):
    with pytest.raises(psa_lookup.LookupError_):
        psa_lookup.parse_cert(answer)
