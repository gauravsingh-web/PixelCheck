# PixelCheck Backend (FastAPI)

In-memory image screening API built with FastAPI, Pillow, NumPy, and Hugging Face Transformers.

## Setup

```bash
copy .env.example .env
pip install -r requirements.txt
uvicorn main:app --reload
```

Server defaults to `http://localhost:8000`.

## Environment variables

See `.env.example`:

- `FRONTEND_ORIGIN`: Allowed CORS origin(s), comma-separated (default `http://localhost:3000`).
- `LOCAL_MODEL_ID`: Hugging Face `image-classification` model ID (default `prithivMLmods/deepfake-detector-model-v1`).
- `ENABLE_LOCAL_MODEL`: `true` or `false`. When `true`, weights are loaded once during app startup.
- `REALITY_DEFENDER_API_KEY`: Optional Reality Defender API key for `RealityDefenderProvider` (disabled silently if blank).
- `HF_API_TOKEN`: Optional Hugging Face Inference API token for `ExternalApiProvider`.
- `SIGHTENGINE_USER` / `SIGHTENGINE_SECRET`: Optional Sightengine `genai` credentials for `ExternalApiProvider`.
- `EXTERNAL_API_URL` / `EXTERNAL_API_KEY` / `EXTERNAL_API_SCORE_PATH`: Optional custom HTTP detector endpoint.
- `PROVIDER_WEIGHTS`: Comma-separated weights, e.g. `reality_defender:0.6,local:0.2,forensics:0.08,external:0.12`.

## Endpoints

- `GET /api/health` — Returns service health, active providers, size limits, and accepted formats.
- `POST /api/detect` — Accepts multipart form field `file` (`JPG`, `PNG`, or `WEBP`, max 10 MB). Rate limited to 20 requests/minute per IP via `slowapi`. Images are inspected in memory (`io.BytesIO`) and immediately discarded.

## Tests

```bash
pytest
```
