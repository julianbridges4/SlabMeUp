"""
Fill in official PSA grades in labels.csv from the cert numbers on your slabs.

    venv\\Scripts\\python eval\\psa_lookup.py              # uses eval/data/labels.csv
    venv\\Scripts\\python eval\\psa_lookup.py --dry-run    # show what would change
    venv\\Scripts\\python eval\\psa_lookup.py --data D:\\my-cards

Setup: sign in at https://www.psacard.com/publicapi to get an access token, then put
it in backend/.env (git ignores that file):

    PSA_API_TOKEN=your-token-here

labels.csv needs a `cert` column. Rows with a cert number and an empty grade are
looked up; rows that already have a grade are left alone. The script fills in
`grade` and `card` (the card's description), and adds any PSA qualifier such as
OC (off-center) to `notes`. The original file is kept as labels.csv.bak.

Responses are cached in psa_cache.json next to labels.csv, so each cert is
fetched once.
"""

import argparse
import csv
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
API_URL = "https://api.psacard.com/publicapi/cert/GetByCertNumber/{cert}"
PAUSE_SECONDS = 1.0  # PSA doesn't publish limits; stay gentle

# PSA qualifiers printed after the grade, e.g. "NM-MT 8 (OC)"
QUALIFIERS = {
    "OC": "off-center",
    "ST": "stain",
    "PD": "print defect",
    "OF": "out of focus",
    "MK": "marks",
    "MC": "miscut",
}


class LookupError_(Exception):
    """A lookup that failed for a reason worth showing the user."""


ACCESS_NOT_APPROVED = (
    "PSA says API access is limited to approved customers, so this account isn't approved yet. "
    "Request access from PSA (see https://www.psacard.com/publicapi), then run this again."
)
BAD_TOKEN = "PSA refused the token. Check PSA_API_TOKEN in backend/.env (tokens can expire)."
STOP_MESSAGES = (ACCESS_NOT_APPROVED, BAD_TOKEN)


# ---------------------------------------------------------------------------
# PSA API
# ---------------------------------------------------------------------------

def fetch_cert(cert: str, token: str) -> Dict[str, Any]:
    request = urllib.request.Request(
        API_URL.format(cert=cert),  # digits only (clean_cert)
        headers={"Authorization": f"bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code == 403 and "approved customers" in body:
            raise LookupError_(ACCESS_NOT_APPROVED)
        if e.code in (401, 403, 500):
            # PSA's docs: a 500 usually means invalid credentials
            raise LookupError_(BAD_TOKEN)
        if e.code == 429:
            raise LookupError_("PSA says too many requests. Wait a while and run again; finished certs are cached.")
        raise LookupError_(f"HTTP {e.code} from PSA")
    except urllib.error.URLError as e:
        raise LookupError_(f"Couldn't reach PSA: {e.reason}")


def find_key(data: Any, *names: str) -> Optional[Any]:
    """Depth-first search for the first key matching any name (case-insensitive)."""
    wanted = {n.lower() for n in names}
    if isinstance(data, dict):
        for k, v in data.items():
            if k.lower() in wanted and v not in (None, ""):
                return v
        for v in data.values():
            found = find_key(v, *names)
            if found is not None:
                return found
    elif isinstance(data, list):
        for v in data:
            found = find_key(v, *names)
            if found is not None:
                return found
    return None


def parse_cert(data: Dict[str, Any]) -> Tuple[float, str, List[str]]:
    """Return (grade, card description, qualifiers) or raise LookupError_."""
    message = str(find_key(data, "ServerMessage") or "")
    if find_key(data, "IsValidRequest") is False or message.lower() in ("invalid certno", "no data found"):
        raise LookupError_(f"PSA: {message or 'invalid request'}")

    grade_text = str(find_key(data, "CardGrade", "GradeDescription", "Grade") or "")
    numbers = re.findall(r"\d+(?:\.\d+)?", grade_text)
    if not numbers:
        raise LookupError_(f"no numeric grade in PSA's answer ({grade_text or 'empty'}); fill it in by hand")
    grade = float(numbers[-1])
    if not 1 <= grade <= 10:
        raise LookupError_(f"unexpected grade {grade_text!r}; fill it in by hand")

    qualifiers = [q for q in QUALIFIERS if re.search(rf"\b{q}\b", grade_text)]
    parts = [find_key(data, "Year"), find_key(data, "Brand"), find_key(data, "Subject"),
             find_key(data, "CardNumber") and f"#{find_key(data, 'CardNumber')}",
             find_key(data, "Variety")]
    card = " ".join(str(p) for p in parts if p)
    return grade, card, qualifiers


# ---------------------------------------------------------------------------
# labels.csv
# ---------------------------------------------------------------------------

def read_labels(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    for column in ("cert", "grade", "card", "notes"):
        if column not in fields:
            fields.append(column)
    return fields, rows


def write_labels(path: Path, fields: List[str], rows: List[Dict[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def clean_cert(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def fmt_grade(g: float) -> str:
    return f"{g:g}"


def lookup_all(data_dir: Path, token: str, dry_run: bool = False, fetch=fetch_cert, pause: float = PAUSE_SECONDS) -> int:
    """Fill in grades; return the number of rows filled. `fetch` is replaceable for tests."""
    labels_path = data_dir / "labels.csv"
    if not labels_path.exists():
        sys.exit(f"No labels.csv in {data_dir}. Copy eval/labels.example.csv there and add your cert numbers.")
    cache_path = data_dir / "psa_cache.json"
    cache: Dict[str, Any] = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    fields, rows = read_labels(labels_path)
    todo = [r for r in rows if clean_cert(r.get("cert", "")) and not (r.get("grade") or "").strip()]
    if not todo:
        print("Nothing to look up: every row with a cert number already has a grade.")
        return 0

    filled = 0
    for i, row in enumerate(todo, start=1):
        cert = clean_cert(row["cert"])
        label = f"[{i}/{len(todo)}] {row.get('file') or '(no file)'} cert {cert}"
        try:
            if cert not in cache:
                cache[cert] = fetch(cert, token)
                cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
                if i < len(todo):
                    time.sleep(pause)
            grade, card, qualifiers = parse_cert(cache[cert])
        except LookupError_ as e:
            print(f"{label}: skipped, {e}")
            if str(e) in STOP_MESSAGES or "too many requests" in str(e):
                break  # every later call would fail the same way
            continue

        row["cert"] = cert
        row["grade"] = fmt_grade(grade)
        if card and not (row.get("card") or "").strip():
            row["card"] = card
        notes = [n for n in [(row.get("notes") or "").strip()] if n]
        notes += [f"PSA {q} ({QUALIFIERS[q]})" for q in qualifiers if f"PSA {q}" not in " ".join(notes)]
        row["notes"] = "; ".join(notes)
        filled += 1
        print(f"{label}: {fmt_grade(grade)}" + (f" {' '.join(qualifiers)}" if qualifiers else "") + (f"  {card}" if card else ""))

    if filled and not dry_run:
        shutil.copyfile(labels_path, labels_path.with_suffix(".csv.bak"))
        write_labels(labels_path, fields, rows)
        print(f"\nFilled {filled} grade(s) in {labels_path} (previous version saved as labels.csv.bak).")
    elif filled:
        print(f"\nDry run: would fill {filled} grade(s). Nothing was written.")
    return filled


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=BACKEND / "eval" / "data")
    parser.add_argument("--dry-run", action="store_true", help="show what would change without writing")
    args = parser.parse_args()

    load_dotenv(BACKEND / ".env")
    token = os.getenv("PSA_API_TOKEN", "").strip()
    if not token:
        sys.exit("Set PSA_API_TOKEN in backend/.env first (get a token at https://www.psacard.com/publicapi).")
    lookup_all(args.data, token, dry_run=args.dry_run)
