import io
import json
import httpx
from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin

from config import Settings
from main import create_app
from providers.base import DetectorProvider, ProviderResult, ProviderSignal
from providers.external_api import ExternalApiProvider
from providers.local_model import extract_ai_probability
from providers.metadata_forensics import MetadataForensicsProvider


class MockLocalProvider(DetectorProvider):
    name = "local"
    enabled = True

    def __init__(self, score: float = 0.2) -> None:
        self._score = score

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        return ProviderResult(
            name=self.name,
            score=self._score,
            status="ok",
            signals=[
                ProviderSignal(
                    title="Visual structure aligns with camera photos",
                    detail="Mock local classifier leaned real.",
                    direction="real",
                    strength=0.7,
                )
            ],
        )


def _jpeg_bytes(size: tuple[int, int] = (128, 128)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(80, 110, 95)).save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_health_and_detect_endpoints():
    settings = Settings(enable_local_model=False)
    app = create_app(
        settings=settings,
        providers=[MockLocalProvider(0.18), MetadataForensicsProvider()],
    )
    with TestClient(app) as client:
        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        health_data = health_res.json()
        assert health_data["status"] == "ok"
        assert health_data["maxFileSizeMb"] == 10

        detect_res = client.post(
            "/api/detect",
            files={"file": ("sample.jpg", _jpeg_bytes(), "image/jpeg")},
        )
        assert detect_res.status_code == 200
        payload = detect_res.json()
        assert payload["verdict"] in {"real", "ai_generated", "uncertain"}
        assert 0 <= payload["confidence"] <= 100
        assert 3 <= len(payload["reasons"]) <= 5
        assert payload["metadata"]["format"] == "JPEG"
        assert payload["metadata"]["width"] == 128
        assert payload["processingMs"] >= 1


def test_detect_rejects_bad_content_with_friendly_json():
    settings = Settings(enable_local_model=False)
    app = create_app(settings=settings, providers=[MetadataForensicsProvider()])
    with TestClient(app) as client:
        res = client.post(
            "/api/detect",
            files={"file": ("pretend.jpg", b"not actually a jpeg", "image/jpeg")},
        )
        assert res.status_code == 415
        body = res.json()
        assert body["code"] == "UNSUPPORTED_TYPE"
        assert "JPG, PNG, or WEBP" in body["error"]


def test_forensics_detects_ai_metadata_marker():
    buf = io.BytesIO()
    img = Image.new("RGB", (96, 96), color=(140, 120, 110))
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("parameters", "a calm landscape\nSteps: 30, Sampler: Euler a, CFG scale: 7")
    img.save(buf, format="PNG", pnginfo=png_info)

    provider = MetadataForensicsProvider()
    import asyncio

    result = asyncio.run(provider.analyze(buf.getvalue()))
    assert result.status == "ok"
    assert result.score >= 0.75
    assert any("AI generator metadata" in s.title for s in result.signals)


def test_extract_ai_probability_label_variants():
    assert extract_ai_probability([("Fake", 0.88), ("Real", 0.12)]) > 0.85
    assert extract_ai_probability([("Real", 0.91), ("Artificial", 0.09)]) < 0.12


def test_external_provider_disabled_without_keys_and_works_with_mock():
    disabled = ExternalApiProvider()
    assert disabled.enabled is False

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=json.dumps({"type": {"ai_generated": 0.84}, "status": "success"}))

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sightengine = ExternalApiProvider(
        sightengine_user="user",
        sightengine_secret="secret",
        http_client=client,
    )
    assert sightengine.enabled is True
    import asyncio

    result = asyncio.run(sightengine.analyze(_jpeg_bytes()))
    assert result.status == "ok"
    assert result.score == 0.84
    asyncio.run(client.aclose())


def test_rate_limiting_returns_friendly_429():
    settings = Settings(enable_local_model=False, rate_limit="2/minute")
    app = create_app(settings=settings, providers=[MockLocalProvider(0.25)])
    with TestClient(app) as client:
        raw = _jpeg_bytes()
        assert client.post("/api/detect", files={"file": ("a.jpg", raw, "image/jpeg")}).status_code == 200
        assert client.post("/api/detect", files={"file": ("b.jpg", raw, "image/jpeg")}).status_code == 200
        third = client.post("/api/detect", files={"file": ("c.jpg", raw, "image/jpeg")})
        assert third.status_code == 429
        assert third.json()["code"] == "RATE_LIMITED"


def test_cors_allows_vercel_and_localhost_origins():
    settings = Settings(enable_local_model=False, frontend_origin="https://custom.example.com")
    app = create_app(settings=settings, providers=[MockLocalProvider(0.25)])
    with TestClient(app) as client:
        for origin in (
            "https://pixel-check-smoky.vercel.app",
            "http://localhost:3000",
            "https://custom.example.com",
        ):
            res = client.options(
                "/api/detect",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert res.status_code == 200
            assert res.headers.get("access-control-allow-origin") == origin

