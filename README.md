# SlabMeUp

A mobile app for photographing trading and sports cards and estimating a PSA-style grade (1–10).

You take a photo, a Python backend analyzes it, and the app suggests a grade. You confirm or change the grade and save the card to a collection on your device.

## Current status

- **The app** (Expo / React Native) works: Scan, Collection and Statistics tabs, with cards stored on the device.
- **Grading uses rules, not machine learning.** The backend runs hand-tuned OpenCV checks (card detection, surface lines and creases, centering, edges and corners). Their accuracy hasn't been measured against real graded cards yet.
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
```

There is no automated test suite yet. `backend/test_card_detection.py` is a manual script that sends a synthetic image to a running server.

## PSA grading scale

| Grade | Label  | Grade | Label  |
| ----- | ------ | ----- | ------ |
| 1     | PR     | 6     | EX-MT  |
| 2     | GOOD   | 7     | NM     |
| 3     | VG     | 8     | NM-MT  |
| 4     | VG-EX  | 9     | MINT   |
| 5     | EX     | 10    | GEM-MT |

The app and backend currently show some of these labels wrong. That's a known bug, scheduled to be fixed.
