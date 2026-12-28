"""
Measure grading accuracy against cards with known PSA grades.

    venv\\Scripts\\python eval\\run_eval.py                    # uses eval/data/
    venv\\Scripts\\python eval\\run_eval.py --data D:\\my-cards  # any folder
    venv\\Scripts\\python eval\\run_eval.py --grader hybrid    # Claude judges surface/edges/corners
                                                           # (calls the Anthropic API: costs per card)

The data folder holds the photos and a labels.csv (see labels.example.csv):

    file,cert,grade,holder,notes
    jordan-86.jpg,,8,raw,
    griffey-89.heic,12345678,9.5,slab,

holder says whether the photo shows the card in a PSA slab or raw. It is optional:
when blank, a row with a cert number counts as a slab and any other row as raw.

Each photo goes through the same pipeline as the app (main.run_analysis). Results
go to eval/results/<timestamp>/:

    summary.md   accuracy, bias, slab vs raw, confusion table, which checks track the real grade
    results.csv  one row per card
    review/      per card: the photo with the detected card outlined, and the crop
                 with centering borders and defects drawn on it
"""

import argparse
import asyncio
import base64
import csv
import io
import math
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import logging  # noqa: E402

logging.disable(logging.INFO)  # the services log every step

import main  # noqa: E402
from schemas import AnalysisFailure  # noqa: E402

try:  # iPhone photos are usually HEIC
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    pass

SUB_SCORES = ["surface_condition", "centering", "edge", "corner"]
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}
HOLDERS = ("slab", "raw")
# List prices per million tokens (input, output), for the cost estimate in the summary
PRICES = {"claude-opus-5-6": (4.00, 20.00), "claude-sonnet-5-6": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}
CONFIDENCE_MEASURE = "Confidence vs accuracy (positive = more confident when closer)"


@dataclass
class Row:
    file: str
    true_grade: float
    notes: str = ""
    holder: str = "raw"  # "slab" or "raw"
    holder_guessed: bool = False  # True when not given in labels.csv
    grader: str = ""  # the grader that actually graded it ("opencv" if hybrid fell back)
    reasoning: str = ""
    check_notes: Dict[str, str] = field(default_factory=dict)  # what Claude saw, per check
    detected: bool = False
    ai_grade: Optional[int] = None
    confidence: Optional[float] = None
    sub_scores: Dict[str, Optional[float]] = field(default_factory=dict)
    limiting: List[str] = field(default_factory=list)  # sub-scores equal to the minimum
    unassessed: List[str] = field(default_factory=list)
    centering_split: str = ""
    scratches: int = 0
    creases: int = 0
    seconds: float = 0.0
    error_message: str = ""

    @property
    def error(self) -> Optional[float]:
        return None if self.ai_grade is None else self.ai_grade - self.true_grade


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_labels(data_dir: Path) -> List[Row]:
    labels_path = data_dir / "labels.csv"
    if not labels_path.exists():
        sys.exit(f"No labels.csv in {data_dir}. Copy eval/labels.example.csv there and fill it in.")
    rows, problems = [], []
    with open(labels_path, newline="", encoding="utf-8-sig") as f:
        for n, rec in enumerate(csv.DictReader(f), start=2):
            name = (rec.get("file") or "").strip()
            if not name:
                continue
            if not (rec.get("grade") or "").strip():
                hint = " (run eval/psa_lookup.py to fill it from the cert number)" if (rec.get("cert") or "").strip() else ""
                problems.append(f"line {n}: {name} has no grade yet{hint}")
                continue
            try:
                grade = float(rec.get("grade", ""))
            except ValueError:
                problems.append(f"line {n}: grade {rec.get('grade')!r} is not a number")
                continue
            if not 1 <= grade <= 10:
                problems.append(f"line {n}: grade {grade} is outside 1-10")
                continue
            if not (data_dir / name).exists():
                problems.append(f"line {n}: {name} not found")
                continue
            holder = (rec.get("holder") or "").strip().lower()
            if holder and holder not in HOLDERS:
                problems.append(f"line {n}: holder {holder!r} should be slab, raw or blank")
                continue
            guessed = not holder
            if guessed:
                holder = "slab" if (rec.get("cert") or "").strip() else "raw"
            rows.append(Row(file=name, true_grade=grade, notes=(rec.get("notes") or "").strip(),
                            holder=holder, holder_guessed=guessed))
    labelled = {r.file for r in rows}
    unlabelled = sorted(p.name for p in data_dir.iterdir()
                        if p.suffix.lower() in IMAGE_EXTENSIONS and p.name not in labelled)
    if problems:
        print("labels.csv problems (these rows are skipped):")
        for p in problems:
            print("  " + p)
    if unlabelled:
        print(f"{len(unlabelled)} photo(s) have no label and are skipped: {', '.join(unlabelled[:5])}"
              + (" ..." if len(unlabelled) > 5 else ""))
    return rows


def as_jpeg_bytes(path: Path) -> bytes:
    """Re-encode any supported photo (incl. HEIC) as JPEG, keeping EXIF orientation."""
    image = Image.open(path)
    exif = image.getexif()
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=95, exif=exif.tobytes() if exif else b"")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------

async def evaluate(row: Row, data_dir: Path, review_dir: Path, grader: str = "opencv") -> Row:
    start = time.perf_counter()
    try:
        photo_bytes = as_jpeg_bytes(data_dir / row.file)
        result = await main.run_analysis(photo_bytes, grader=grader)
    except Exception as e:  # keep going; a crash is a result too
        row.error_message = f"{type(e).__name__}: {e}"
        row.seconds = time.perf_counter() - start
        return row
    row.seconds = time.perf_counter() - start

    if isinstance(result, AnalysisFailure):
        row.error_message = result.error
        save_review(review_dir, row, photo_bytes, None)
        return row

    g = result.psa_grade
    row.detected = True
    row.ai_grade = g.grade
    row.grader = g.grader
    row.reasoning = g.reasoning
    row.check_notes = dict(g.check_notes)
    row.confidence = g.confidence
    row.sub_scores = {k: getattr(g.breakdown, k) for k in SUB_SCORES}
    measured = {k: v for k, v in row.sub_scores.items() if v is not None}
    low = min(measured.values())
    row.limiting = [k for k, v in measured.items() if math.isclose(v, low, abs_tol=1e-6)]
    row.unassessed = list(g.unassessed)
    c = result.centering
    if c.score is not None:
        row.centering_split = f"L/R {split(c.left, c.right)} T/B {split(c.top, c.bottom)}"
    row.scratches = len(result.surface_condition.scratch_coords)
    row.creases = len(result.surface_condition.crease_coords)
    save_review(review_dir, row, photo_bytes, result)
    return row


def split(a: float, b: float) -> str:
    return f"{round(100 * a / (a + b))}/{round(100 * b / (a + b))}" if a + b > 0 else "-"


# ---------------------------------------------------------------------------
# Review images
# ---------------------------------------------------------------------------

def save_review(review_dir: Path, row: Row, photo_bytes: bytes, result) -> None:
    upright = np.array(Image.open(io.BytesIO(main.normalize_image(photo_bytes))))
    panel_h = 900
    photo = resize_to_height(cv2.cvtColor(upright, cv2.COLOR_RGB2BGR), panel_h)
    panels = [photo]

    if result is not None:
        scale = panel_h / upright.shape[0]
        b = result.detection.boundaries
        cv2.rectangle(photo, (int(b.x * scale), int(b.y * scale)),
                      (int((b.x + b.width) * scale), int((b.y + b.height) * scale)), (0, 255, 0), 3)

        crop = cv2.imdecode(np.frombuffer(base64.b64decode(result.centered_crop), np.uint8), cv2.IMREAD_COLOR)
        sx = crop.shape[1] / result.analysis_size.width
        sy = crop.shape[0] / result.analysis_size.height
        c = result.centering
        if c.score is not None:
            h, w = crop.shape[:2]
            for x in (int(c.left * sx), int(w - c.right * sx)):
                cv2.line(crop, (x, 0), (x, h), (255, 200, 0), 2)
            for y in (int(c.top * sy), int(h - c.bottom * sy)):
                cv2.line(crop, (0, y), (w, y), (255, 200, 0), 2)
        for s in result.surface_condition.scratch_coords:
            cv2.circle(crop, (int(s.x * sx), int(s.y * sy)), 14, (0, 0, 255), 2)
        for k in result.surface_condition.crease_coords:
            cv2.circle(crop, (int(k.x * sx), int(k.y * sy)), 14, (0, 140, 255), 2)
        panels.append(resize_to_height(crop, panel_h))

    sheet = np.hstack(panels)
    header = np.full((70, sheet.shape[1], 3), 25, np.uint8)
    verdict = (f"true {fmt_grade(row.true_grade)}  ai {row.ai_grade}  conf {row.confidence:.0%}"
               if row.detected else f"true {fmt_grade(row.true_grade)}  NOT ANALYZED: {row.error_message}")
    cv2.putText(header, f"{row.file}   {verdict}", (12, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
    review_dir.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(review_dir / (Path(row.file).stem + ".jpg")), np.vstack([header, sheet]))


def resize_to_height(image: np.ndarray, height: int) -> np.ndarray:
    return cv2.resize(image, (max(1, int(image.shape[1] * height / image.shape[0])), height))


# ---------------------------------------------------------------------------
# Metrics and report
# ---------------------------------------------------------------------------

def fmt_grade(g: float) -> str:
    return f"{g:g}"


def spearman(xs: List[float], ys: List[float]) -> Optional[float]:
    """Rank correlation; None if there are fewer than 3 points or no variation."""
    if len(xs) < 3:
        return None

    def ranks(v):
        order = np.argsort(v, kind="mergesort")
        r = np.empty(len(v))
        r[order] = np.arange(len(v))
        # average ranks for ties
        vals = np.asarray(v)
        for val in np.unique(vals):
            idx = vals == val
            r[idx] = r[idx].mean()
        return r

    rx, ry = ranks(xs), ranks(ys)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def summarize(rows: List[Row], grader: str = "opencv", vision: Optional[Dict] = None) -> str:
    done = [r for r in rows if r.detected]
    lines = ["# Grading accuracy", ""]
    lines.append(f"Grader: **{grader}**"
                 + (" (OpenCV measures centering; Claude judges surface, edges and corners)" if grader == "hybrid" else ""))
    lines.append("")
    lines.append(f"{len(rows)} cards, {len(done)} analyzed ({pct(len(done), len(rows))}). "
                 "The AI grades in whole numbers; half grades such as 8.5 are compared as 8.5.")
    lines.append("")
    if grader == "hybrid":
        lines += vision_section(done, vision or {})
    if not done:
        lines.append("No card was analyzed, so there is nothing to score. See review/ for what went wrong.")
        return "\n".join(lines + failures_section(rows))

    lines += ["## Overall", "", "| Measure | Value |", "| --- | --- |"]
    lines += [f"| {name} | {value} |" for name, value in accuracy_measures(rows)]
    lines.append("")
    lines += holder_section(rows)

    lines += ["## True grade (rows) vs AI grade (columns)", ""]
    true_bins = sorted({math.floor(r.true_grade) for r in done})
    lines.append("| true \\ AI | " + " | ".join(str(g) for g in range(1, 11)) + " |")
    lines.append("| --- |" + " --- |" * 10)
    for t in true_bins:
        counts = [sum(1 for r in done if math.floor(r.true_grade) == t and r.ai_grade == a) for a in range(1, 11)]
        lines.append(f"| **{t}** | " + " | ".join(str(c) if c else "·" for c in counts) + " |")
    lines.append("")

    lines += [
        "## Checks",
        "",
        "A useful check has a clearly positive correlation with the true grade. "
        "\"Sets the grade\" counts how often it was the lowest score, which decides the grade.",
        "",
        "| Check | Correlation with true grade | Sets the grade | Not assessed |",
        "| --- | --- | --- | --- |",
    ]
    for k in SUB_SCORES:
        pairs = [(r.sub_scores[k], r.true_grade) for r in done if r.sub_scores.get(k) is not None]
        corr = spearman([p[0] for p in pairs], [p[1] for p in pairs])
        limiting = sum(1 for r in done if k in r.limiting)
        missing = sum(1 for r in done if k in r.unassessed)
        lines.append(f"| {k.replace('_condition', '')} | {fmt_corr(corr)} | {pct(limiting, len(done))} | "
                     f"{pct(missing, len(done))} |")
    lines.append("")

    worst = sorted(done, key=lambda r: abs(r.error), reverse=True)[:10]
    lines += ["## Biggest misses", "", "| Card | Holder | True | AI | Set by | Centering | Notes |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in worst:
        lines.append(f"| {r.file} | {r.holder} | {fmt_grade(r.true_grade)} | {r.ai_grade} | {', '.join(r.limiting)} | "
                     f"{r.centering_split or 'not assessed'} | {r.notes} |")
    lines.append("")
    seconds = [r.seconds for r in rows]
    lines.append(f"Average analysis time: {sum(seconds) / len(seconds):.1f} s per card.")
    return "\n".join(lines + failures_section(rows))


def accuracy_measures(rows: List[Row]) -> List[Tuple[str, str]]:
    """(measure, value) pairs for a group of cards; values are "-" when none was analyzed."""
    done = [r for r in rows if r.detected]
    if not done:
        names = ["Mean absolute error", "Exact (within 0.5)", "Within 1 grade", "Within 2 grades",
                 "Bias (AI minus true)", "Rank correlation, AI vs true", CONFIDENCE_MEASURE]
        return [(n, "-") for n in names]
    errors = np.array([r.error for r in done])
    abs_err = np.abs(errors)
    return [
        ("Mean absolute error", f"{abs_err.mean():.2f} grades"),
        ("Exact (within 0.5)", pct(int((abs_err <= 0.5).sum()), len(done))),
        ("Within 1 grade", pct(int((abs_err <= 1).sum()), len(done))),
        ("Within 2 grades", pct(int((abs_err <= 2).sum()), len(done))),
        ("Bias (AI minus true)", f"{errors.mean():+.2f} grades ({bias_word(errors.mean())})"),
        ("Rank correlation, AI vs true",
         fmt_corr(spearman([r.ai_grade for r in done], [r.true_grade for r in done]))),
        (CONFIDENCE_MEASURE, fmt_corr(spearman([r.confidence for r in done], list(-abs_err)))),
    ]


def vision_section(done: List[Row], vision: Dict) -> List[str]:
    """How many cards the vision model graded, and what it cost."""
    fell_back = [r.file for r in done if r.grader != "hybrid"]
    out = []
    if fell_back:
        out.append(f"**{len(fell_back)} of {len(done)} analyzed cards fell back to OpenCV** because the vision call "
                   f"failed (the reason is in the reasoning column of results.csv): {', '.join(fell_back[:5])}" + (" ..." if len(fell_back) > 5 else ""))
        out.append("")
    model = vision.get("model", "")
    tokens_in, tokens_out = vision.get("input_tokens", 0), vision.get("output_tokens", 0)
    cost = ""
    if model in PRICES:
        dollars = (tokens_in * PRICES[model][0] + tokens_out * PRICES[model][1]) / 1e6
        calls = max(1, vision.get("calls", 0))
        cost = f", about ${dollars:.2f} at list price (${dollars / calls:.3f} per card)"
    out.append(f"Vision model {model or '?'}: {vision.get('calls', 0)} calls, "
               f"{tokens_in:,} input and {tokens_out:,} output tokens{cost}.")
    out.append("")
    return out


def holder_section(rows: List[Row]) -> List[str]:
    """Accuracy for cards photographed in the slab next to raw cards."""
    groups = {h: [r for r in rows if r.holder == h] for h in HOLDERS}
    out = ["## Slab vs raw", ""]
    guessed = sum(1 for r in rows if r.holder_guessed)
    if guessed:
        out += [f"{guessed} of {len(rows)} rows have no holder in labels.csv; those with a cert number "
                "are counted as slabs and the rest as raw.", ""]
    missing = [h for h in HOLDERS if not groups[h]]
    if missing:
        only = HOLDERS[0] if missing == ["raw"] else HOLDERS[1]
        out += [f"All {len(rows)} cards are {only}, so there is nothing to compare.", ""]
        return out

    measures = {h: accuracy_measures(groups[h]) for h in HOLDERS}
    out += ["| Measure | Slab | Raw |", "| --- | --- | --- |"]
    out.append("| Analyzed | " + " | ".join(
        pct(sum(1 for r in groups[h] if r.detected), len(groups[h])) for h in HOLDERS) + " |")
    for i, (name, _) in enumerate(measures["slab"]):
        out.append(f"| {name} | " + " | ".join(measures[h][i][1] for h in HOLDERS) + " |")
    for k in SUB_SCORES:
        out.append(f"| {k.replace('_condition', '')} not assessed | " + " | ".join(
            pct(sum(1 for r in groups[h] if r.detected and k in r.unassessed),
                sum(1 for r in groups[h] if r.detected)) for h in HOLDERS) + " |")
    out.append("")
    return out


def failures_section(rows: List[Row]) -> List[str]:
    failed = [r for r in rows if not r.detected]
    if not failed:
        return []
    out = ["", "## Not analyzed", "", "| Card | Holder | True | Reason |", "| --- | --- | --- | --- |"]
    out += [f"| {r.file} | {r.holder} | {fmt_grade(r.true_grade)} | {r.error_message} |" for r in failed]
    return out


def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "0/0"


def fmt_corr(c: Optional[float]) -> str:
    return "n/a" if c is None else f"{c:+.2f}"


def bias_word(b: float) -> str:
    if abs(b) < 0.25:
        return "no clear bias"
    return "grades too high" if b > 0 else "grades too low"


def write_results_csv(rows: List[Row], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "holder", "grader", "true_grade", "ai_grade", "error", "confidence", *SUB_SCORES,
                    "set_by", "unassessed", "centering_split", "scratches", "creases", "seconds",
                    "not_analyzed_reason", "reasoning", "check_notes", "notes"])
        for r in rows:
            w.writerow([r.file, r.holder, r.grader, fmt_grade(r.true_grade), r.ai_grade or "",
                        "" if r.error is None else f"{r.error:+g}",
                        "" if r.confidence is None else f"{r.confidence:.2f}",
                        *["" if r.sub_scores.get(k) is None else f"{r.sub_scores[k]:.3f}" for k in SUB_SCORES],
                        " ".join(r.limiting), " ".join(r.unassessed), r.centering_split,
                        r.scratches, r.creases, f"{r.seconds:.2f}", r.error_message, r.reasoning,
                        " | ".join(f"{k}: {v}" for k, v in r.check_notes.items()), r.notes])


# ---------------------------------------------------------------------------

def run(data_dir: Path, out_dir: Path, grader: str = "opencv") -> Path:
    rows = load_labels(data_dir)
    if not rows:
        sys.exit("No labelled photos to evaluate.")
    out_dir.mkdir(parents=True, exist_ok=True)
    review_dir = out_dir / "review"

    async def all_rows():
        done = []
        for i, row in enumerate(rows, start=1):
            done.append(await evaluate(row, data_dir, review_dir, grader))
            status = f"AI {row.ai_grade}" if row.detected else f"not analyzed ({row.error_message})"
            if row.detected and grader == "hybrid" and row.grader != "hybrid":
                status += " (vision failed, OpenCV grade)"
            print(f"[{i}/{len(rows)}] {row.file}: true {fmt_grade(row.true_grade)}, {status}")
        return done

    service = main.vision_grading_service
    before = dict(service.totals)
    results = asyncio.run(all_rows())
    vision = {k: service.totals[k] - before[k] for k in before}
    vision["model"] = service.model
    write_results_csv(results, out_dir / "results.csv")
    summary = summarize(results, grader, vision)
    (out_dir / "summary.md").write_text(summary, encoding="utf-8")
    return out_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=BACKEND / "eval" / "data")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--grader", choices=main.GRADERS, default="opencv",
                        help="hybrid sends each card to Claude (needs ANTHROPIC_API_KEY; costs per card)")
    args = parser.parse_args()
    out = args.out or BACKEND / "eval" / "results" / (datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{args.grader}")
    run(args.data, out, args.grader)
    print(f"\nReport: {out / 'summary.md'}")
