# SlabMeUp

Expo / React Native app (TypeScript, Expo Router) with a FastAPI + OpenCV backend that estimates PSA-style grades from card photos. See README.md for how the pieces fit together.

## Commands

- Typecheck: `npx tsc --noEmit`
- Lint: `npm run lint`
- Run the app: `npm start` (Expo Go) or `npm run web`
- Run the backend: `backend\run_server.bat`, or `backend\venv\Scripts\python backend\run_server.py`
- Python for the backend is `backend/venv` (Python 3.13). The root `.venv` is a stray copy; don't use it.

Run the typecheck and lint after any frontend change.

## Layout

- `app/`: screens. `_layout.tsx` defines the three tabs (scan, collection, stats). Any other file here becomes a route, so don't add non-screen files to `app/`.
- `src/types/card.ts`: the `Card` type as stored on the device. `src/context/CardContext.tsx` re-exports it and holds the app-wide state.
- `src/types/analysis.ts`: the backend response as the scan screen reads it. `src/utils/analysisMapping.ts` turns it into the `aiAnalysis` saved on a card.
- `src/components/scan/`: pieces of the scan screen.
- `src/utils/mlBackendService.ts`: backend client. Web and native upload through different code paths, and both must keep working.
- `backend/main.py`: routes. `/api/batch-analyze` is the one the app uses.
- `backend/services/`: one class per analysis step. `psa_grading.py` sets the grade to the weakest sub-score (grade-down).
- `ml/`: placeholder code, not wired in. Don't treat it as working.

## Conventions and gotchas

- The backend response shape and the app's parsing (`extractAIAnalysisData` in `src/utils/analysisMapping.ts`) must stay in sync. A field the app reads that the backend doesn't return is silently treated as empty.
- Sub-scores are 0–1. When a check fails, it falls back to 0.5, which caps the grade at about 5 without telling anyone.
- Don't commit `.env`, `ngrok.exe`, `venv/` or `__pycache__/`. They're in `.gitignore`.
- UI uses a dark theme: background `#0a0a0a`, surfaces `#1a1a1a`, borders `#333`, accent `#51cf66`.
