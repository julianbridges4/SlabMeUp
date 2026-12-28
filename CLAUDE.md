# SlabMeUp

Expo / React Native app (TypeScript, Expo Router) with a FastAPI + OpenCV backend that estimates PSA-style grades from card photos. See README.md for how the pieces fit together.

## Commands

- Typecheck: `npx tsc --noEmit`
- Lint: `npm run lint`
- Backend tests: `backend\venv\Scripts\python -m pytest backend/tests -q` (install `backend/requirements-dev.txt` first)
- Accuracy on real graded cards: `backend\venv\Scripts\python backend/eval/run_eval.py` (photos + labels.csv in `backend/eval/data/`). Re-run it before and after any change to detection or scoring, and compare the summaries.
- Run the app: `npm start` (Expo Go) or `npm run web`
- Run the backend: `backend\run_server.bat`, or `backend\venv\Scripts\python backend\run_server.py`
- Backend image: `docker build -t slabmeup-backend backend`. Only `main.py`, `schemas.py`, `services/` and `requirements.txt` go in; a new top-level backend module needs a `COPY` line in `backend/Dockerfile`.
- Deploy: `backend\deploy-cloudrun.ps1 -Project <id>` (Cloud Run). It is outward-facing and the user's account: never run it without being asked. Files that must not be uploaded go in `backend/.gcloudignore` as well as `.dockerignore`.
- `backend/requirements.txt` must install from scratch (`pip check` clean); the Docker build is the test of that.
- Python for the backend is `backend/venv` (Python 3.13). The root `.venv` is a stray copy; don't use it.

Run the typecheck and lint after any frontend change, and the backend tests after any backend change.

## Layout

- `app/`: screens. `_layout.tsx` defines the three tabs (scan, collection, stats). Any other file here becomes a route, so don't add non-screen files to `app/`.
- `src/types/card.ts`: the `Card` type as stored on the device. `src/context/CardContext.tsx` re-exports it and holds the app-wide state.
- `src/types/analysis.ts`: the backend response as the scan screen reads it. `src/utils/analysisMapping.ts` turns it into the `aiAnalysis` saved on a card.
- `src/components/scan/`: pieces of the scan screen.
- `src/utils/mlBackendService.ts`: backend client. Web and native upload through different code paths, and both must keep working.
- `backend/main.py`: routes and the pipeline (`run_analysis`): detect the card, deskew it into a portrait crop, run every check on the crop, then grade. `/api/batch-analyze` is the one the app uses.
- `backend/schemas.py`: the response contract. `src/types/analysis.ts` mirrors it field for field.
- `backend/services/`: one class per analysis step. `psa_grading.py` sets the grade to the weakest measured sub-score (grade-down).
- `backend/services/vision_grading.py`: the hybrid grader's Claude call (surface, edges, corners). Off unless `SLABMEUP_GRADER=hybrid`; a failed call falls back to the OpenCV scores. Tests use a fake client; never call the real API from tests. `run_eval.py --grader hybrid` does call it and costs money, so ask before running it.
- `src/utils/cardImages.ts`: copies photos and crops into the document directory. Never save camera cache URIs on a card.
- `ml/`: placeholder code, not wired in. Don't treat it as working.

## Conventions and gotchas

- Change `backend/schemas.py` and `src/types/analysis.ts` together. `extractAIAnalysisData` in `src/utils/analysisMapping.ts` converts the response into what's saved on a card.
- Sub-scores are 0–1. A check that can't run returns `None`/`null`, never a placeholder like 0.5: grading leaves it out and lists it in `psa_grade.unassessed`.
- Saved positions (defects, centering borders) are fractions of the card crop, not pixels.
- Grade labels live in `src/utils/grades.ts` and `psa_grading.py`. Keep them identical.
- Don't commit `.env`, `ngrok.exe`, `venv/` or `__pycache__/`. They're in `.gitignore`.
- UI uses a dark theme: background `#0a0a0a`, surfaces `#1a1a1a`, borders `#333`, accent `#51cf66`.
