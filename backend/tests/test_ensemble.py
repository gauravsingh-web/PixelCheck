import asyncio
import pytest

from ensemble import EnsembleEngine, EnsembleUnavailableError, confidence_to_verdict, parse_provider_weights
from providers.base import DetectorProvider, ProviderResult, ProviderSignal
from schemas import ImageMetadata


class StubProvider(DetectorProvider):
    def __init__(
        self,
        name: str,
        score: float = 0.5,
        status: str = "ok",
        enabled: bool = True,
        delay: float = 0.0,
        raise_error: bool = False,
        signals: list[ProviderSignal] | None = None,
    ) -> None:
        self.name = name
        self._score = score
        self._status = status
        self.enabled = enabled
        self._delay = delay
        self._raise_error = raise_error
        self._signals = signals or []

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        if self._delay > 0:
            await asyncio.sleep(self._delay)
        if self._raise_error:
            raise RuntimeError("boom")
        return ProviderResult(
            name=self.name,
            score=self._score,
            status=self._status,  # type: ignore[arg-type]
            signals=self._signals,
        )


def _sample_meta() -> ImageMetadata:
    return ImageMetadata(
        width=800,
        height=600,
        format="JPEG",
        sizeBytes=102400,
        hasExif=False,
        exifSummary="No camera EXIF metadata found in file",
    )


def test_parse_provider_weights():
    parsed = parse_provider_weights("local:0.5, forensics:0.2, external:0.3, invalid")
    assert parsed == {"local": 0.5, "forensics": 0.2, "external": 0.3}


def test_confidence_to_verdict_boundaries():
    assert confidence_to_verdict(0) == "real"
    assert confidence_to_verdict(39) == "real"
    assert confidence_to_verdict(40) == "uncertain"
    assert confidence_to_verdict(50) == "uncertain"
    assert confidence_to_verdict(60) == "uncertain"
    assert confidence_to_verdict(61) == "ai_generated"
    assert confidence_to_verdict(100) == "ai_generated"


def test_ensemble_weighted_average_and_reasons():
    providers = [
        StubProvider(
            "local",
            score=0.9,
            signals=[
                ProviderSignal(
                    title="Synthetic visual patterns",
                    detail="Vision classifier saw strong synthetic patterns.",
                    direction="ai",
                    strength=0.9,
                )
            ],
        ),
        StubProvider(
            "forensics",
            score=0.6,
            signals=[
                ProviderSignal(
                    title="No camera data found in file",
                    detail="EXIF metadata is absent.",
                    direction="ai",
                    strength=0.4,
                )
            ],
        ),
        StubProvider("external", score=0.1, enabled=False),
    ]
    engine = EnsembleEngine(providers, weights={"local": 0.5, "forensics": 0.2, "external": 0.3})
    result = asyncio.run(engine.evaluate(b"dummy", _sample_meta()))

    # Normalized weights between local (0.5) and forensics (0.2) -> (0.5*0.9 + 0.2*0.6)/0.7 = 0.8143 -> 81
    assert result.confidence == 81
    assert result.verdict == "ai_generated"
    assert 3 <= len(result.reasons) <= 5
    assert [p.name for p in result.providers] == ["local", "forensics"]


def test_ensemble_tolerates_timeout_and_exception():
    providers = [
        StubProvider("local", score=0.15, delay=0.5),  # exceeds 0.05s timeout
        StubProvider("forensics", score=0.22),
        StubProvider("external", raise_error=True),
    ]
    engine = EnsembleEngine(
        providers,
        weights={"local": 0.5, "forensics": 0.2, "external": 0.3},
        timeout_seconds=0.05,
    )
    result = asyncio.run(engine.evaluate(b"dummy", _sample_meta()))

    assert result.confidence == 22
    assert result.verdict == "real"
    statuses = {p.name: p.status for p in result.providers}
    assert statuses == {"local": "failed", "forensics": "ok", "external": "failed"}


def test_ensemble_raises_when_all_providers_fail():
    providers = [
        StubProvider("local", status="failed"),
        StubProvider("forensics", raise_error=True),
    ]
    engine = EnsembleEngine(providers)
    with pytest.raises(EnsembleUnavailableError):
        asyncio.run(engine.evaluate(b"dummy", _sample_meta()))
