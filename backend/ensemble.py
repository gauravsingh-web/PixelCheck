from __future__ import annotations

import asyncio
import time
from typing import Iterable

from providers.base import DetectorProvider, ProviderResult, ProviderSignal
from schemas import (
    DetectResponse,
    ImageMetadata,
    ProviderSummary,
    RealityDefenderDetails,
    RealityDefenderModelResult,
    ReasonItem,
)

DEFAULT_WEIGHTS: dict[str, float] = {
    "reality_defender": 0.6,
    "local": 0.2,
    "forensics": 0.08,
    "external": 0.12,
}


class EnsembleUnavailableError(Exception):
    """Raised when no enabled provider completes successfully."""


def parse_provider_weights(raw: str) -> dict[str, float]:
    """Parse PROVIDER_WEIGHTS formatted as 'reality_defender:0.6,local:0.2,forensics:0.08,external:0.12'."""
    weights: dict[str, float] = {}
    for entry in raw.split(","):
        item = entry.strip()
        if not item or ":" not in item:
            continue
        name, raw_val = item.split(":", 1)
        name = name.strip().lower()
        try:
            value = float(raw_val.strip())
        except ValueError:
            continue
        if name and value >= 0.0:
            weights[name] = value
    return weights


def confidence_to_verdict(confidence: int) -> str:
    if 40 <= confidence <= 60:
        return "uncertain"
    if confidence < 40:
        return "real"
    return "ai_generated"


class EnsembleEngine:
    """Runs enabled DetectorProviders concurrently and combines them into a DetectResponse."""

    def __init__(
        self,
        providers: Iterable[DetectorProvider],
        weights: dict[str, float] | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.providers = list(providers)
        self.weights = weights or dict(DEFAULT_WEIGHTS)
        self.timeout_seconds = timeout_seconds

    async def _run_single(self, provider: DetectorProvider, image_bytes: bytes) -> ProviderResult:
        provider_timeout = (
            provider.timeout_seconds
            if getattr(provider, "timeout_seconds", None) is not None
            else self.timeout_seconds
        )
        try:
            result = await asyncio.wait_for(
                provider.analyze(image_bytes),
                timeout=provider_timeout,
            )
            return result
        except asyncio.TimeoutError:
            return ProviderResult(
                name=provider.name,
                score=0.5,
                status="failed",
                error=f"Timed out after {int(provider_timeout)}s.",
                latency_ms=int(provider_timeout * 1000),
            )
        except Exception as exc:
            return ProviderResult(
                name=provider.name,
                score=0.5,
                status="failed",
                error=f"Unexpected error ({type(exc).__name__}).",
                latency_ms=0,
            )

    def _select_reasons(
        self,
        ok_results: list[ProviderResult],
        norm_weights: dict[str, float],
        verdict: str,
        metadata: ImageMetadata,
    ) -> list[ReasonItem]:
        candidates: list[tuple[float, ProviderSignal, float]] = []
        for res in ok_results:
            p_weight = norm_weights.get(res.name, 0.2)
            for sig in res.signals:
                if verdict == "ai_generated":
                    align_bonus = 1.0 if sig.direction == "ai" else (0.45 if sig.direction == "neutral" else 0.15)
                elif verdict == "real":
                    align_bonus = 1.0 if sig.direction == "real" else (0.45 if sig.direction == "neutral" else 0.15)
                else:
                    align_bonus = 0.85 if sig.direction == "neutral" else 0.75

                priority = (0.4 + p_weight) * (0.35 + sig.strength) * align_bonus
                weight_val = max(0.05, min(1.0, round(p_weight * (0.5 + 0.5 * sig.strength), 2)))
                candidates.append((priority, sig, weight_val))

        candidates.sort(key=lambda item: item[0], reverse=True)

        reasons: list[ReasonItem] = []
        seen_titles: set[str] = set()
        counter_count = 0
        for _, sig, weight_val in candidates:
            is_counter = (
                (verdict == "ai_generated" and sig.direction == "real")
                or (verdict == "real" and sig.direction == "ai")
            )
            if is_counter and counter_count >= 1:
                continue
            key = sig.title.strip().lower()
            if key in seen_titles:
                continue
            seen_titles.add(key)
            if is_counter:
                counter_count += 1
            reasons.append(ReasonItem(title=sig.title, detail=sig.detail, weight=weight_val))
            if len(reasons) == 5:
                break

        fallbacks: list[ReasonItem] = [
            ReasonItem(
                title="File format and resolution checked",
                detail=(
                    f"Inspected a {metadata.width}×{metadata.height} {metadata.format} image. "
                    "Resizing or re-saving images can soften subtle pixel artifacts."
                ),
                weight=0.15,
            ),
            ReasonItem(
                title="Camera metadata inspection",
                detail=metadata.exifSummary,
                weight=0.15,
            ),
            ReasonItem(
                title="Combined weighted screening score",
                detail=(
                    f"Result combines {len(ok_results)} active signal source"
                    f"{'s' if len(ok_results) != 1 else ''}. Screening tools estimate probability, not proof."
                ),
                weight=0.2,
            ),
        ]

        for fb in fallbacks:
            if len(reasons) >= 3:
                break
            if fb.title.lower() not in seen_titles:
                seen_titles.add(fb.title.lower())
                reasons.append(fb)

        return reasons[:5]

    def _build_provider_summary(self, res: ProviderResult) -> ProviderSummary:
        if res.status == "ok" and res.details and "aiProbability" in res.details:
            models = [
                RealityDefenderModelResult(**m)
                for m in (res.details.get("models") or [])
                if isinstance(m, dict)
            ]
            return ProviderSummary(
                name=res.name,
                score=round(max(0.0, min(1.0, res.score)), 4),
                status=res.status,
                aiProbability=int(res.details["aiProbability"]),
                overallStatus=str(res.details.get("status") or "UNKNOWN"),
                models=models,
            )

        return ProviderSummary(
            name=res.name,
            score=round(max(0.0, min(1.0, res.score)), 4),
            status=res.status,
        )

    async def evaluate(self, image_bytes: bytes, metadata: ImageMetadata) -> DetectResponse:
        started = time.perf_counter()
        enabled_providers = [p for p in self.providers if p.enabled]
        if not enabled_providers:
            raise EnsembleUnavailableError("No image detection providers are currently enabled.")

        results = await asyncio.gather(
            *(self._run_single(provider, image_bytes) for provider in enabled_providers)
        )

        ok_results = [r for r in results if r.status == "ok"]
        if not ok_results:
            raise EnsembleUnavailableError(
                "All image detection checks failed or timed out. Please try again."
            )

        raw_weights = {
            r.name: max(0.0, float(self.weights.get(r.name.lower(), 0.2)))
            for r in ok_results
        }
        total_weight = sum(raw_weights.values())
        if total_weight <= 0.0:
            norm_weights = {r.name: 1.0 / len(ok_results) for r in ok_results}
        else:
            norm_weights = {name: w / total_weight for name, w in raw_weights.items()}

        weighted_score = sum(r.score * norm_weights[r.name] for r in ok_results)
        confidence = int(round(max(0.0, min(1.0, weighted_score)) * 100))
        verdict = confidence_to_verdict(confidence)

        reasons = self._select_reasons(ok_results, norm_weights, verdict, metadata)
        provider_summaries = [self._build_provider_summary(r) for r in results]

        rd_summary: RealityDefenderDetails | None = None
        for r in ok_results:
            if r.name == "reality_defender" and r.details and "aiProbability" in r.details:
                rd_models = [
                    RealityDefenderModelResult(**m)
                    for m in (r.details.get("models") or [])
                    if isinstance(m, dict)
                ]
                rd_summary = RealityDefenderDetails(
                    status=str(r.details.get("status") or "UNKNOWN"),
                    aiProbability=int(r.details["aiProbability"]),
                    models=rd_models,
                )
                break

        processing_ms = max(1, int((time.perf_counter() - started) * 1000))

        return DetectResponse(
            verdict=verdict,
            confidence=confidence,
            reasons=reasons,
            metadata=metadata,
            providers=provider_summaries,
            realityDefender=rd_summary,
            processingMs=processing_ms,
        )
