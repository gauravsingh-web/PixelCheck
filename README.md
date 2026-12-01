# PixelCheck

An honest, editorial-style image authenticity screening tool. Users upload a JPG, PNG, or WEBP image (or paste from clipboard) and receive a plain-English verdict—**Likely real**, **Likely AI-generated**, or **Not sure**—along with weighted reasons, file metadata, and a printable report.

> **Note:** PixelCheck is an image screening tool, not a fake-news detector and not forensic proof. No detector is 100% accurate.

---

## Project structure

```text
.
├── backend/                  # FastAPI API + pluggable detection providers
│   ├── providers/
│   │   ├── base.py              # Abstract DetectorProvider & ProviderResult
│   │   ├── reality_defender.py  # Reality Defender SDK detector
│   │   ├── metadata_forensics.py  # Pillow/NumPy EXIF, ELA, noise checks
│   │   ├── external_api.py      # Generic HTTP, Hugging Face API, Sightengine
│   │   └── local_model.py       # Lightweight disabled stub (no PyTorch)
│   ├── tests/                # pytest unit & API tests
│   ├── config.py             # Typed environment settings
│   ├── ensemble.py           # Concurrent provider runner & weighted scoring
│   ├── image_utils.py        # In-memory magic-byte & Pillow validation
│   ├── schemas.py            # Pydantic request/response models
│   ├── main.py               # FastAPI entrypoint (/api/health, /api/detect)
│   ├── requirements.txt
│   └── .env.example
└── frontend/                 # Next.js 14 (App Router) + TypeScript + Tailwind CSS
    ├── src/
    │   ├── app/              # /, /analyze, /history, /about
    │   ├── components/       # UploadBox, ResultView, ConfidenceMeter, etc.
    │   ├── context/          # In-memory upload handoff + toast notifications
    │   └── lib/              # API client, localStorage history, brand config
    ├── public/samples/       # Built-in sample images for quick testing
    ├── package.json
    └── .env.example
```

---

## Architecture overview

1. **Client validation & upload (`frontend`)**: Validates file extension/MIME and 10 MB limit in the browser, verifies image decoding, and sends multipart `POST /api/detect` to FastAPI. History is saved locally in `localStorage` using compressed thumbnails—no database is used.
2. **In-memory validation (`backend/image_utils.py`)**: Reads uploaded bytes into memory (`BytesIO`), checks magic bytes (`JPEG`, `PNG`, `WEBP`), enforces the 10 MB limit and pixel bounds, and decodes pixels with Pillow without writing any file to disk.
3. **Concurrent ensemble (`backend/ensemble.py`)**: Runs all enabled `DetectorProvider` instances in parallel via `asyncio.gather` with a 20-second timeout per provider. Individual failures or timeouts are isolated and marked `"failed"`, while remaining providers' weights are re-normalized.
4. **Honest verdict mapping**:
   - `< 40`: **Likely real** (`"real"`)
   - `40–60`: **Not sure** (`"uncertain"`)
   - `> 60`: **Likely AI-generated** (`"ai_generated"`)

---

## Quick start

### 1. Start the backend

```bash
cd backend
cp .env.example .env      # On Windows PowerShell: copy .env.example .env
pip install -r requirements.txt
uvicorn main:app --reload
```

The API runs at `http://localhost:8000` (health check: `http://localhost:8000/api/health`).
All image screening runs using lightweight API providers (`RealityDefenderProvider`, `ExternalApiProvider`) and Pillow/NumPy forensics so it fits comfortably within Render's Free tier (512 MB RAM).

### 2. Start the frontend

```bash
cd frontend
cp .env.example .env.local  # On Windows PowerShell: copy .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

### 3. Run backend tests

```bash
cd backend
pytest
```

---

## How to add a new AI model provider

PixelCheck's detection pipeline is pluggable via the `DetectorProvider` abstract base class in `backend/providers/base.py`.

1. **Create a provider file** under `backend/providers/`, e.g. `backend/providers/custom_onnx.py`:

```python
from providers.base import DetectorProvider, ProviderResult, ProviderSignal


class CustomOnnxProvider(DetectorProvider):
    name = "custom_onnx"

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    async def warmup(self) -> None:
        # Optional: load model weights once during FastAPI startup
        pass

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        # Process image_bytes strictly in memory (io.BytesIO) and return a 0..1 AI probability
        score = 0.25
        return ProviderResult(
            name=self.name,
            score=score,
            status="ok",
            signals=[
                ProviderSignal(
                    title="Frequency spectrum check",
                    detail="Radial spectrum matches typical camera roll-off.",
                    direction="real",
                    strength=0.6,
                )
            ],
        )
```

2. **Export it** in `backend/providers/__init__.py` and register it in `build_providers()` inside `backend/main.py`:

```python
def build_providers(settings: Settings) -> list[DetectorProvider]:
    return [
        RealityDefenderProvider(...),
        MetadataForensicsProvider(),
        ExternalApiProvider(...),
        CustomOnnxProvider(enabled=True),
    ]
```

3. **Assign its weight** in `backend/.env` using `PROVIDER_WEIGHTS`:

```env
PROVIDER_WEIGHTS=reality_defender:0.50,forensics:0.15,external:0.15,custom_onnx:0.20
```

4. **Test it**: `EnsembleEngine` automatically runs your new provider concurrently with the existing ones, enforces the 20-second timeout, and folds its `signals` into the `"Why we think this"` list.

---

## Renaming the placeholder brand

To rename **PixelCheck**, update `BRAND.name` in `frontend/src/lib/brand.ts` and the service title in `backend/main.py`.
