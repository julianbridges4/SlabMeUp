# SlabMeUp

A mobile app for photographing trading and sports cards and estimating a PSA-style grade (1–10).

You take a photo, a Python backend analyzes it, and the app suggests a grade. You confirm or change the grade and save the card to a collection on your device.

## Current status

- **The app** (Expo / React Native) works: Scan, Collection and Statistics tabs, with cards stored on the device.
- **Grading uses rules, not machine learning.** The backend finds the card, straightens it, then runs hand-tuned OpenCV checks on it. Their accuracy hasn't been measured against real graded cards yet. On synthetic test photos:
  - **Detection and centering work.** Centering is scored against PSA's front-centering limits (55/45 or better for a 10, 60/40 for a 9, and so on).
  - **Surface is unreliable.** Straight lines in the artwork can count as scratches.
  - **Edges and corners don't discriminate yet.** They score near-perfect on every card.
- **Checks that can't run are left out.** For example, centering can't be measured on a card with no border. The grade is based on the remaining checks, those left out are listed, and confidence is lowered.
- **[ml/](ml/) is placeholder code.** It contains sketches of TFLite and Core ML integration that are not used, and [backend/models/](backend/models/) is empty.
- **The backend runs on your PC.** To reach it from a phone, you use your local network or an ngrok tunnel. Nothing is deployed.

## How it fits together

```
app/ (Expo Router screens)          backend/ (FastAPI + OpenCV)
  scan.tsx ── photo ──────────────▶ POST /api/batch-analyze
                                       card_detection     → is there a card, where, tilt
                                       image_processing   → quality, centering, edges/corners
                                       scratch_detection  → scratches, creases, surface score
                                       psa_grading        → grade = weakest of the scores above
  collection.tsx ◀── result ─────── JSON report
  stats.tsx
src/
  context/CardContext.tsx   app-wide card state
  utils/storage.ts          AsyncStorage persistence
  utils/mlBackendService.ts backend client (compression, upload, retries)
```

## Running it

### App

```bash
npm install
npm start          # Expo Go: scan the QR code
npm run web        # browser at http://localhost:8081
```

The app finds the backend through `EXPO_PUBLIC_BACKEND_URL` in `.env` (copy `.env.example`). If that isn't set, it uses `http://localhost:8000`. A phone can't reach `localhost` on your PC, so for a phone use your PC's LAN IP (for example `http://192.168.1.20:8000`) or an ngrok URL.

### Backend (Windows)

```bash
cd backend
python -m venv venv
venv\Scripts\pip install -r requirements.txt
run_server.bat                 # serves on 0.0.0.0:8000; API docs at /docs
```

To reach the backend from a phone outside your network, install `pyngrok` (`venv\Scripts\pip install pyngrok`), run `venv\Scripts\python run_with_tunnel.py`, and put the printed URL into `EXPO_PUBLIC_BACKEND_URL`.

### Checks

```bash
npx tsc --noEmit   # typecheck
npm run lint

cd backend
venv\Scripts\pip install -r requirements-dev.txt   # once
venv\Scripts\python -m pytest tests -q
```

The backend tests use synthetic card photos with known geometry (`backend/tests/synthetic.py`). They check detection, centering, rotation handling and the response format. They don't show whether grades match real PSA grades.

## Measuring accuracy

`backend/eval/run_eval.py` grades photos of cards whose PSA grade you already know, then reports how close the backend gets.

1. **Collect photos** into `backend/eval/data/`. Git ignores this folder, so your photos stay on your machine. JPEG, PNG and iPhone HEIC all work.
   - Use **one card per photo**, filling a good part of the frame, with the whole card (or slab) visible.
   - Use a **plain, dark background**, even light and no glare across the card. Slabs reflect a lot, so tilt the slab or the light until the glare is off the card.
   - Slabbed cards are fine; the card is found inside the holder.
   - **Spread the grades:** a mix of 6s through 10s teaches far more than twenty 10s.
2. **Label them** in `backend/eval/data/labels.csv`, using the format in `backend/eval/labels.example.csv`: the file name, the PSA grade (half grades like 8.5 are fine) and optional notes.
   - **Slabs:** you can type just the cert number in a `cert` column, leave `grade` empty, and fill in the grades from PSA:
     1. Put your PSA API token in `backend/.env` as `PSA_API_TOKEN=...`. Git ignores that file. PSA only allows API access for approved accounts, so request access first.
     2. Run `venv\Scripts\python eval\psa_lookup.py` from `backend`. Add `--dry-run` to preview.

     It fills in the grade and card name, notes qualifiers such as OC (off-center), keeps a backup as `labels.csv.bak`, and caches each answer so no cert is looked up twice.
   - **Slab or raw:** an optional `holder` column (`slab` or `raw`) says how each card was photographed, and the report compares accuracy for the two. When it's blank, a row with a cert number counts as a slab and anything else as raw.
3. **Run it** (install `backend/requirements-dev.txt` first):

   ```bash
   cd backend
   venv\Scripts\python eval\run_eval.py
   ```

The report goes to `backend/eval/results/<date-time>/`:
- `summary.md` gives the average error, the share within 1 grade, whether grades run high or low, a true-vs-AI grade table, how well each check tracks the real grade, and the biggest misses.
- `results.csv` has one row per card.
- `review/` has an image per card showing the detected card, the centering borders and the defects found. When a grade is far off, look here first.

## PSA grading scale

| Grade | Label  | Grade | Label  |
| ----- | ------ | ----- | ------ |
| 1     | PR     | 6     | EX-MT  |
| 2     | GOOD   | 7     | NM     |
| 3     | VG     | 8     | NM-MT  |
| 4     | VG-EX  | 9     | MINT   |
| 5     | EX     | 10    | GEM-MT |
