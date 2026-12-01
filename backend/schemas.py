from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class ReasonItem(BaseModel):
    title: str
    detail: str
    weight: float = Field(ge=0.0, le=1.0)


class ImageMetadata(BaseModel):
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    format: str
    sizeBytes: int = Field(ge=1)
    hasExif: bool
    exifSummary: str


class RealityDefenderModelResult(BaseModel):
    name: str
    status: str
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    aiProbability: int | None = Field(default=None, ge=0, le=100)


class RealityDefenderDetails(BaseModel):
    status: str
    aiProbability: int = Field(ge=0, le=100)
    models: list[RealityDefenderModelResult] = Field(default_factory=list)


class ProviderSummary(BaseModel):
    name: str
    score: float = Field(ge=0.0, le=1.0)
    status: Literal["ok", "failed"]
    aiProbability: int | None = Field(default=None, ge=0, le=100)
    overallStatus: str | None = None
    models: list[RealityDefenderModelResult] | None = None


class DetectResponse(BaseModel):
    verdict: Literal["real", "ai_generated", "uncertain"]
    confidence: int = Field(ge=0, le=100)
    reasons: list[ReasonItem]
    metadata: ImageMetadata
    providers: list[ProviderSummary]
    realityDefender: RealityDefenderDetails | None = None
    processingMs: int = Field(ge=0)


class HealthProviderInfo(BaseModel):
    name: str
    enabled: bool
    ready: bool
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    providers: list[HealthProviderInfo]
    maxFileSizeMb: int
    allowedFormats: list[str]
