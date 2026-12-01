from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal
from pydantic import BaseModel, Field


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
