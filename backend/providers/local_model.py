from __future__ import annotations

from providers.base import DetectorProvider, ProviderResult, extract_ai_probability

__all__ = ["LocalModelProvider", "extract_ai_probability"]


class LocalModelProvider(DetectorProvider):
    """Disabled lightweight placeholder (local PyTorch/Transformers loading removed for 512 MB deployments)."""

    name = "local"

    def __init__(self, model_id: str = "", enabled: bool = False) -> None:
        self.model_id = model_id
        self.enabled = False

    @property
    def is_ready(self) -> bool:
        return False

    @property
    def status_detail(self) -> str:
        return "Disabled (lightweight API + forensics mode)"

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        return ProviderResult(
            name=self.name,
            score=0.5,
            status="failed",
            error="Local PyTorch model is disabled in lightweight deployment mode.",
            latency_ms=0,
        )
