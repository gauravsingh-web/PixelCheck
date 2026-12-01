# PixelCheck Backend (FastAPI)

Lightweight, in-memory image screening API built with FastAPI, Pillow, NumPy, `httpx`, and the Reality Defender SDK—designed to fit comfortably within Render's Free tier (512 MB RAM).

## Setup

```bash
copy .env.example .env
pip install -r requirements.txt
uvicorn main:app --reload
```

Server defaults to `http://localhost:8000`.

### Render Free Tier Start Command

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`

## Environment variables

See `.env.example`:

- `FRONTEND_ORIGIN`: Allowed CORS origin(s), comma-separated (`http://localhost:3000` and `https://pixel-check-smoky.vercel.app` are always allowed in `main.py`).
- `REALITY_DEFENDER_API_KEY`: Reality Defender API key for `RealityDefenderProvider` (disabled silently if blank).
- `HF_API_TOKEN`: Optional Hugging Face Inference API token for `ExternalApiProvider`.
- `HF_API_MODEL_ID`: Model ID used when `HF_API_TOKEN` is configured (default `prithivMLmods/deepfake-detector-model-v1`).
- `SIGHTENGINE_USER` / `SIGHTENGINE_SECRET`: Optional Sightengine `genai` credentials for `ExternalApiProvider`.
- `EXTERNAL_API_URL` / `EXTERNAL_API_KEY` / `EXTERNAL_API_SCORE_PATH`: Optional custom HTTP detector endpoint.
- `PROVIDER_WEIGHTS`: Comma-separated weights, e.g. `reality_defender:0.6,forensics:0.2,external:0.2`.

## Endpoints

- `GET /api/health` — Returns service health, active providers, size limits, and accepted formats.
- `POST /api/detect` — Accepts multipart form field `file` (`JPG`, `PNG`, or `WEBP`, max 10 MB). Rate limited to 20 requests/minute per IP via `slowapi`. Images are inspected in memory (`io.BytesIO`) and immediately discarded.

## Tests

```bash
pytest
```
