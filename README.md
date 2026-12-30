# SlabMeUp

A mobile app for photographing trading and sports cards and estimating a PSA-style grade (1–10).

You take a photo, a Python backend analyzes it, and the app suggests a grade. You confirm or change the grade and save the card to a collection on your device.

## Current status

- **The app** (Expo / React Native) works: Scan, Collection and Statistics tabs, with cards stored on the device.
- **Grading uses rules, not machine learning.** The backend finds the card, straightens it, then runs hand-tuned OpenCV checks on it. Their accuracy hasn't been measured against real graded cards yet. On synthetic test photos:
  - **Detection and centering work.** Centering is scored against PSA's front-centering limits (55/45 or better for a 10, 60/40 for a 9, and so on).
  - **Surface is unreliable.** Straight lines in the artwork can count as scratches.
  - **Edges and corners don't discriminate yet.** They score near-perfect on every card.
- **Hybrid grading is available but off by default, and untested on real cards.** With `SLABMEUP_GRADER=hybrid`, OpenCV still measures centering, and Claude judges surface, edges and corners from the straightened card plus close-ups of its corners. Each scan then sends the card photo to the Anthropic API and costs a few cents. If the call fails, the grade falls back to the built-in checks and the reasoning says so. See [Hybrid grading](#hybrid-grading).
- **Checks that can't run are left out.** For example, centering can't be measured on a card with no border. The grade is based on the remaining checks, those left out are listed, and confidence is lowered.
- **[ml/](ml/) is placeholder code.** It contains sketches of TFLite and Core ML integration that are not used, and [backend/models/](backend/models/) is empty.
- **The backend is hosted on Google Cloud Run**, with OpenCV grading (hybrid is off). See [Hosting on Google Cloud Run](#hosting-on-google-cloud-run). You can still run it on your PC for development.
- **The app runs through Expo Go** (Expo SDK 58), which needs your PC running `npx expo start` on the same Wi-Fi as the phone. There's no installable build yet.

## How it fits together

```
app/ (Expo Router screens)          backend/ (FastAPI + OpenCV)
  scan.tsx ── photo ──────────────▶ POST /api/batch-analyze
                                       card_detection     → is there a card, where, tilt
                                       image_processing   → quality, centering, edges/corners
                                       scratch_detection  → scratches, creases, surface score
                                       vision_grading     → (hybrid only) Claude: surface, edges, corners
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

The app finds the backend through `EXPO_PUBLIC_BACKEND_URL` in `.env` (copy `.env.example`). If that isn't set, it uses `http://localhost:8000`. A phone can't reach `localhost` on your PC, so for a phone use the Cloud Run URL (see [Hosting on Google Cloud Run](#hosting-on-google-cloud-run)), your PC's LAN IP (for example `http://192.168.1.20:8000`) or an ngrok URL.

Expo Go only opens projects built for its own SDK version, and the app stores carry only the newest one. If Expo Go says the project is incompatible, the project needs an Expo SDK upgrade. Expo Go also needs the CLI signed in to the same Expo account: run `npx expo login` once.

### Backend (Windows)

```bash
cd backend
python -m venv venv
venv\Scripts\pip install -r requirements.txt
run_server.bat                 # serves on 0.0.0.0:8000; API docs at /docs
```

To reach the backend from a phone outside your network, install `pyngrok` (`venv\Scripts\pip install pyngrok`), run `venv\Scripts\python run_with_tunnel.py`, and put the printed URL into `EXPO_PUBLIC_BACKEND_URL`.

### Backend in Docker (what a host runs)

[backend/Dockerfile](backend/Dockerfile) builds the image any container host can run. It listens on `$PORT` (default 8000) and runs in production mode: the `/docs` page is off.

```bash
cd backend
docker build -t slabmeup-backend .
docker run -p 8000:8000 -e SLABMEUP_API_KEY=pick-a-long-random-string slabmeup-backend
```

Settings a hosted backend should have (see `backend/.env.example`). Set them in the host's dashboard; never bake them into the image:
- `SLABMEUP_API_KEY`: when set, every `/api/` request needs the header `X-API-Key`. Put the same value in the app's `EXPO_PUBLIC_API_KEY`. The key ships inside the app, so it keeps out casual traffic and scanners, not a determined attacker.
- `ALLOWED_ORIGINS`: the web app's URL, if you host the web version. The phone app doesn't need it.
- `ANTHROPIC_API_KEY` and `SLABMEUP_GRADER=hybrid`, only to use hybrid grading. Every scan then costs money, which is another reason to set the API key.
- `MAX_UPLOAD_MB` (default 15).

### Hosting on Google Cloud Run

[backend/deploy-cloudrun.ps1](backend/deploy-cloudrun.ps1) builds the image in Google Cloud and runs it on Cloud Run. Re-run it to deploy each update. At personal-use volume this should stay within Cloud Run's free tier; storing the image costs a few cents a month at most.

1. **Once:**
   - Create a Google Cloud project with billing turned on (https://console.cloud.google.com).
   - Set a budget alert on it (Billing → Budgets & alerts), for example $5.
   - Install the gcloud CLI (https://cloud.google.com/sdk/docs/install) and run `gcloud auth login`.
2. **Deploy** from PowerShell:

   ```powershell
   cd backend
   .\deploy-cloudrun.ps1 -Project your-project-id
   ```

   The first run turns on the Google Cloud services it needs and creates a random app API key in Secret Manager (`slabmeup-api-key`). It then builds, deploys and checks `/health`, and prints the service URL.
3. **Point the app at it** in the repo-root `.env`, then restart Expo:

   ```
   EXPO_PUBLIC_BACKEND_URL=https://slabmeup-backend-....run.app
   EXPO_PUBLIC_API_KEY=...   # gcloud secrets versions access latest --secret slabmeup-api-key
   ```

How the service is set up, and why:
- **Scales to zero.** It costs nothing while idle, but the first scan after a quiet spell waits a few seconds for an instance to start.
- **One scan per instance (`--concurrency 1`).** The image analysis blocks while it runs, so each instance handles one scan, and Cloud Run starts more instances for more scans.
- **At most 3 instances (`-MaxInstances`).** This caps both cost and how many scans run at once.
- **Hybrid grading:** `.\deploy-cloudrun.ps1 -Project your-project-id -Hybrid` turns it on. The first time, it asks for your Anthropic API key without showing it, and stores it in Secret Manager (`anthropic-api-key`). Each scan then costs a few cents.
- **Build permissions:** new projects don't give the default compute service account the right to build, so the script grants it the Cloud Run Builder role (`roles/run.builder`). If a build still fails with a permissions error, the message names the account; grant the role it asks for under IAM.
- **Antivirus that scans HTTPS** (AVG, Avast and others) makes every gcloud call fail with `CERTIFICATE_VERIFY_FAILED`. Give gcloud a copy of its certificate bundle with the antivirus root certificate appended, and point `gcloud config set core/custom_ca_certs_file <file>` at it.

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

## Hybrid grading

1. Set up credentials: put `ANTHROPIC_API_KEY=...` in `backend/.env` (git ignores it), or run `ant auth login` once (ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart).
2. Compare it with the built-in checks on your graded cards. Each hybrid run calls the API once per card, and the summary reports the tokens used and the estimated cost:

   ```bash
   cd backend
   venv\Scripts\python eval\run_eval.py --grader opencv
   venv\Scripts\python eval\run_eval.py --grader hybrid
   ```
3. To use it in the app, set `SLABMEUP_GRADER=hybrid` in `backend/.env` and restart the backend. The scan results then say which grader ran and show what Claude saw for each check.

The model is `claude-opus-5-6` unless `SLABMEUP_VISION_MODEL` names another; that model requires the 30-day data retention that is the API's default. In hybrid mode the scratch and crease markers on the card image still come from OpenCV, so they can disagree with Claude's surface note.

## PSA grading scale

| Grade | Label  | Grade | Label  |
| ----- | ------ | ----- | ------ |
| 1     | PR     | 6     | EX-MT  |
| 2     | GOOD   | 7     | NM     |
| 3     | VG     | 8     | NM-MT  |
| 4     | VG-EX  | 9     | MINT   |
| 5     | EX     | 10    | GEM-MT |
