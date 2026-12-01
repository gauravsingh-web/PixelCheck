from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal
from pydantic import BaseModel, Field

_FAKE_KEYWORDS = (
    "fake",
    "ai",
    "artificial",
    "generated",
    "deepfake",
    "synthetic",
    "diffusion",
    "manipulated",
    "sdxl",
    "midjourney",
)
_REAL_KEYWORDS = ("real", "human", "authentic", "natural", "photo", "original")


def extract_ai_probability(label_scores: list[tuple[str, float]]) -> float:
    """Map arbitrary classifier label names onto a 0..1 AI-generated probability."""
    if not label_scores:
        raise ValueError("Classifier produced empty label scores.")

    ai_prob = 0.0
    real_prob = 0.0
    matched_ai = False
    matched_real = False

    for label, prob in label_scores:
        normalized = label.strip().lower()
        if any(token in normalized for token in _FAKE_KEYWORDS):
            ai_prob += float(prob)
            matched_ai = True
        elif any(token in normalized for token in _REAL_KEYWORDS):
            real_prob += float(prob)
            matched_real = True

    if matched_ai and matched_real:
        total = ai_prob + real_prob
        return max(0.0, min(1.0, ai_prob / total if total > 0 else 0.5))
    if matched_ai:
        return max(0.0, min(1.0, ai_prob))
    if matched_real:
        return max(0.0, min(1.0, 1.0 - real_prob))

    if len(label_scores) >= 2:
        return max(0.0, min(1.0, float(label_scores[0][1])))
    return 0.5


class ProviderSignal(BaseModel):
    """A single human-readable observation produced by a detector provider."""

    title: str
    detail: str
    direction: Literal["ai", "real", "neutral"]
    strength: float = Field(default=0.5, ge=0.0, le=1.0)


class ProviderResult(BaseModel):
    """Normalized output returned by every DetectorProvider implementation."""

    name: str
    score: float = Field(ge=0.0, le=1.0, description="Probability of AI-generation/manipulation (0=real, 1=AI).")
    status: Literal["ok", "failed"] = "ok"
    signals: list[ProviderSignal] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    latency_ms: int = Field(default=0, ge=0)


class DetectorProvider(ABC):
    """Pluggable interface for all image detection providers."""

    name: str
    enabled: bool = True
    timeout_seconds: float | None = None

    @abstractmethod
    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        """Analyze raw image bytes in memory and return a normalized ProviderResult."""

    async def warmup(self) -> None:
        """Optional startup hook for loading weights or verifying readiness."""
        return None

    @property
    def is_ready(self) -> bool:
        """Whether this provider is ready to accept requests immediately."""
        return self.enabled

    @property
    def status_detail(self) -> str:
        return "Ready" if self.enabled else "Disabled by configuration"
