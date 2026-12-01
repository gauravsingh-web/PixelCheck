import asyncio
import io
import os
from PIL import Image
from fastapi.testclient import TestClient
from realitydefender import RealityDefenderError

from config import Settings
from ensemble import EnsembleEngine, DEFAULT_WEIGHTS
from main import create_app
from providers.base import DetectorProvider, ProviderResult, ProviderSignal
from providers.metadata_forensics import MetadataForensicsProvider
from providers.reality_defender import RealityDefenderProvider
from schemas import ImageMetadata


def _jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(110, 125, 130)).save(buf, format="JPEG")
    return buf.getvalue()


class FakeRealityDefenderClient:
    def __init__(
        self,
        *,
        upload_error: Exception | None = None,
        result_error: Exception | None = None,
        delay: float = 0.0,
        result_payload: dict | None = None,
    ) -> None:
        self.upload_error = upload_error
        self.result_error = result_error
        self.delay = delay
        self.result_payload = result_payload or {
            "request_id": "req-123",
            "status": "MANIPULATED",
            "score": 0.87,
            "models": [
                {"name": "rd-img-ensemble", "status": "MANIPULATED", "score": 0.87},
                {"name": "rd-gan-detector", "status": "AUTHENTIC", "score": 0.14},
            ],
            "heatmaps": None,
        }
        self.uploaded_paths: list[str] = []
        self.uploaded_existed_during_call = False
        self.cleanup_called = False

    async def upload(self, file_path: str) -> dict:
        self.uploaded_paths.append(file_path)
        self.uploaded_existed_during_call = os.path.isfile(file_path)
        if self.upload_error:
            raise self.upload_error
        return {"request_id": "req-123", "media_id": "med-456"}

    async def get_result(self, request_id: str) -> dict:
        if self.delay > 0:
            await asyncio.sleep(self.delay)
        if self.result_error:
            raise self.result_error
        return self.result_payload

    async def cleanup(self) -> None:
        self.cleanup_called = True


def test_reality_defender_disabled_when_key_missing():
    provider = RealityDefenderProvider(api_key="")
    assert provider.enabled is False


def test_reality_defender_success_temp_file_and_cleanup():
    raw = _jpeg_bytes()
    fake = FakeRealityDefenderClient()
    provider = RealityDefenderProvider(
        api_key="test-key",
        client_factory=lambda _key: fake,
    )
    assert provider.enabled is True

    result = asyncio.run(provider.analyze(raw))
    assert result.status == "ok"
    assert result.score == 0.87
    assert fake.uploaded_existed_during_call is True
    assert fake.cleanup_called is True
    assert len(fake.uploaded_paths) == 1
    assert fake.uploaded_paths[0].endswith(".jpg")
    # Temp file must be deleted after completion
    assert not os.path.exists(fake.uploaded_paths[0])

    assert result.details["status"] == "MANIPULATED"
    assert result.details["aiProbability"] == 87
    assert len(result.details["models"]) == 2
    assert result.details["models"][0]["aiProbability"] == 87


def test_reality_defender_handles_timeout_unauthorized_and_invalid_file():
    raw = _jpeg_bytes()

    # 1. Timeout
    timeout_client = FakeRealityDefenderClient(delay=0.25)
    timeout_provider = RealityDefenderProvider(
        api_key="test-key",
        timeout_seconds=0.05,
        client_factory=lambda _key: timeout_client,
    )
    res_timeout = asyncio.run(timeout_provider.analyze(raw))
    assert res_timeout.status == "failed"
    assert "timed out" in (res_timeout.error or "").lower()
    assert timeout_client.cleanup_called is True
    assert not os.path.exists(timeout_client.uploaded_paths[0])

    # 2. Unauthorized key
    unauth_client = FakeRealityDefenderClient(
        upload_error=RealityDefenderError("Unauthorized", "unauthorized")
    )
    unauth_provider = RealityDefenderProvider(
        api_key="bad-key",
        client_factory=lambda _key: unauth_client,
    )
    res_unauth = asyncio.run(unauth_provider.analyze(raw))
    assert res_unauth.status == "failed"
    assert "unauthorized" in (res_unauth.error or "").lower()
    assert unauth_client.cleanup_called is True
    assert not os.path.exists(unauth_client.uploaded_paths[0])

    # 3. Invalid file
    invalid_client = FakeRealityDefenderClient(
        upload_error=RealityDefenderError("Unsupported file", "invalid_file")
    )
    invalid_provider = RealityDefenderProvider(
        api_key="test-key",
        client_factory=lambda _key: invalid_client,
    )
    res_invalid = asyncio.run(invalid_provider.analyze(raw))
    assert res_invalid.status == "failed"
    assert invalid_client.cleanup_called is True
    assert not os.path.exists(invalid_client.uploaded_paths[0])


def test_ensemble_rebalanced_weights_and_graceful_fallback():
    assert DEFAULT_WEIGHTS == {
        "reality_defender": 0.6,
        "local": 0.2,
        "forensics": 0.08,
        "external": 0.12,
    }

    class StubLocal(DetectorProvider):
        name = "local"
        enabled = True

        async def analyze(self, image_bytes: bytes) -> ProviderResult:
            return ProviderResult(
                name="local",
                score=0.2,
                status="ok",
                signals=[
                    ProviderSignal(
                        title="Visual structure aligns with camera photos",
                        detail="Mock local signal.",
                        direction="real",
                        strength=0.6,
                    )
                ],
            )

    raw = _jpeg_bytes()
    meta = ImageMetadata(
        width=64,
        height=64,
        format="JPEG",
        sizeBytes=len(raw),
        hasExif=False,
        exifSummary="No camera EXIF metadata found in file",
    )

    # Case A: Reality Defender succeeds with 0.90 -> (0.6*0.9 + 0.2*0.2)/0.8 = 0.725 -> round(72.5) = 72
    fake_ok = FakeRealityDefenderClient(
        result_payload={
            "request_id": "r1",
            "status": "MANIPULATED",
            "score": 0.9,
            "models": [{"name": "rd-img", "status": "MANIPULATED", "score": 0.9}],
        }
    )
    rd_ok = RealityDefenderProvider(api_key="k", client_factory=lambda _k: fake_ok)
    engine_ok = EnsembleEngine([rd_ok, StubLocal()])
    resp_ok = asyncio.run(engine_ok.evaluate(raw, meta))
    assert resp_ok.confidence == 72
    assert resp_ok.verdict == "ai_generated"
    assert resp_ok.realityDefender is not None
    assert resp_ok.realityDefender.aiProbability == 90
    assert resp_ok.realityDefender.status == "MANIPULATED"
    assert len(resp_ok.realityDefender.models) == 1

    # Case B: Reality Defender fails -> other providers continue cleanly, realityDefender is None
    fake_fail = FakeRealityDefenderClient(
        upload_error=RealityDefenderError("Unauthorized", "unauthorized")
    )
    rd_fail = RealityDefenderProvider(api_key="k", client_factory=lambda _k: fake_fail)
    engine_fallback = EnsembleEngine([rd_fail, StubLocal()])
    resp_fallback = asyncio.run(engine_fallback.evaluate(raw, meta))
    assert resp_fallback.confidence == 20
    assert resp_fallback.verdict == "real"
    assert resp_fallback.realityDefender is None


def test_api_detect_includes_reality_defender_when_enabled():
    fake = FakeRealityDefenderClient(
        result_payload={
            "request_id": "r2",
            "status": "AUTHENTIC",
            "score": 0.12,
            "models": [{"name": "rd-img", "status": "AUTHENTIC", "score": 0.12}],
        }
    )
    rd = RealityDefenderProvider(api_key="k", client_factory=lambda _k: fake)
    settings = Settings(enable_local_model=False)
    app = create_app(settings=settings, providers=[rd, MetadataForensicsProvider()])
    with TestClient(app) as client:
        res = client.post("/api/detect", files={"file": ("photo.jpg", _jpeg_bytes(), "image/jpeg")})
        assert res.status_code == 200
        body = res.json()
        assert body["realityDefender"] == {
            "status": "AUTHENTIC",
            "aiProbability": 12,
            "models": [
                {"name": "rd-img", "status": "AUTHENTIC", "score": 0.12, "aiProbability": 12}
            ],
        }
