from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import time
from typing import Any, Callable

from realitydefender import RealityDefender, RealityDefenderError

from providers.base import DetectorProvider, ProviderResult, ProviderSignal

logger = logging.getLogger(__name__)


def _detect_temp_suffix(image_bytes: bytes) -> str:
    """Choose a file suffix matching the image magic bytes for SDK file validation."""
    if len(image_bytes) >= 3 and image_bytes[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if len(image_bytes) >= 8 and image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if len(image_bytes) >= 12 and image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return ".webp"
    return ".bin"


def _to_ai_probability(score_0_to_1: float) -> int:
    clamped = max(0.0, min(1.0, float(score_0_to_1)))
    return int(round(clamped * 100))


def _normalize_model_results(models: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for item in models or []:
        raw_score = item.get("score")
        norm_score: float | None = None
        ai_prob: int | None = None
        if isinstance(raw_score, (int, float)):
            val = float(raw_score)
            norm_score = round(val / 100.0, 4) if val > 1.0 else round(max(0.0, min(1.0, val)), 4)
            ai_prob = _to_ai_probability(norm_score)

        formatted.append(
            {
                "name": str(item.get("name") or "Unknown"),
                "status": str(item.get("status") or "UNKNOWN"),
                "score": norm_score,
                "aiProbability": ai_prob,
            }
        )
    return formatted


class RealityDefenderProvider(DetectorProvider):
    """Detection provider backed by the official Reality Defender Python SDK."""

    name = "reality_defender"
    timeout_seconds = 30.0

    def __init__(
        self,
        api_key: str = "",
        timeout_seconds: float = 30.0,
        client_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.timeout_seconds = timeout_seconds
        self._client_factory = client_factory or (lambda key: RealityDefender(api_key=key))
        self.enabled = bool(self.api_key)

    @property
    def status_detail(self) -> str:
        if not self.enabled:
            return "Disabled (REALITY_DEFENDER_API_KEY not set)"
        return "Configured (Reality Defender SDK)"

    def _build_signals(
        self,
        score: float,
        ai_probability: int,
        overall_status: str,
        models: list[dict[str, Any]],
    ) -> list[ProviderSignal]:
        model_count = len(models)
        model_note = (
            f" across {model_count} sub-model{'s' if model_count != 1 else ''}"
            if model_count > 0
            else ""
        )

        if score >= 0.65:
            return [
                ProviderSignal(
                    title="Reality Defender flagged synthetic patterns",
                    detail=(
                        f"Reality Defender returned status {overall_status} with a {ai_probability}% "
                        f"AI probability{model_note}."
                    ),
                    direction="ai",
                    strength=min(1.0, max(0.55, (score - 0.5) * 2.0)),
                )
            ]
        if score <= 0.35:
            return [
                ProviderSignal(
                    title="Reality Defender found authentic cues",
                    detail=(
                        f"Reality Defender returned status {overall_status} with a {ai_probability}% "
                        f"AI probability{model_note}."
                    ),
                    direction="real",
                    strength=min(1.0, max(0.55, (0.5 - score) * 2.0)),
                )
            ]
        return [
            ProviderSignal(
                title="Reality Defender reported an uncertain score",
                detail=(
                    f"Reality Defender returned status {overall_status} with a {ai_probability}% "
                    f"AI probability{model_note}."
                ),
                direction="neutral",
                strength=0.5,
            )
        ]

    async def _scan_with_temp_file(self, rd: Any, temp_path: str) -> dict[str, Any]:
        upload_res = await rd.upload(file_path=temp_path)
        request_id = upload_res.get("request_id") if isinstance(upload_res, dict) else None
        if not request_id:
            raise RealityDefenderError("Missing request_id from upload response", "server_error")
        return await rd.get_result(request_id)

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        if not self.enabled:
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error="Reality Defender API key is not configured.",
                latency_ms=0,
            )

        started = time.perf_counter()
        temp_path: str | None = None
        rd: Any = None

        try:
            suffix = _detect_temp_suffix(image_bytes)
            fd, temp_path = tempfile.mkstemp(prefix="pixelcheck_rd_", suffix=suffix)
            with os.fdopen(fd, "wb") as tmp_file:
                tmp_file.write(image_bytes)

            rd = self._client_factory(self.api_key)
            raw_result = await asyncio.wait_for(
                self._scan_with_temp_file(rd, temp_path),
                timeout=self.timeout_seconds,
            )

            raw_score = raw_result.get("score")
            if raw_score is None:
                return ProviderResult(
                    name=self.name,
                    score=0.5,
                    status="failed",
                    error="Reality Defender scan did not produce a numeric score in time.",
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )

            normalized_score = round(max(0.0, min(1.0, float(raw_score))), 4)
            ai_probability = _to_ai_probability(normalized_score)
            overall_status = str(raw_result.get("status") or "UNKNOWN")
            models = _normalize_model_results(raw_result.get("models"))

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return ProviderResult(
                name=self.name,
                score=normalized_score,
                status="ok",
                signals=self._build_signals(normalized_score, ai_probability, overall_status, models),
                details={
                    "status": overall_status,
                    "aiProbability": ai_probability,
                    "score": normalized_score,
                    "models": models,
                },
                latency_ms=elapsed_ms,
            )

        except asyncio.TimeoutError:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.warning("Reality Defender timed out after %.1fs", self.timeout_seconds)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error=f"Reality Defender timed out after {int(self.timeout_seconds)}s.",
                latency_ms=elapsed_ms,
            )

        except RealityDefenderError as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if exc.code == "unauthorized":
                friendly = "Reality Defender API key was rejected (unauthorized)."
            elif exc.code in ("invalid_file", "file_too_large"):
                friendly = "Reality Defender rejected the file format or size."
            elif exc.code == "timeout":
                friendly = "Reality Defender timed out while awaiting scan results."
            else:
                friendly = f"Reality Defender request failed ({exc.code})."
            logger.warning("Reality Defender error (%s): %s", exc.code, exc.message)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error=friendly,
                latency_ms=elapsed_ms,
            )

        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.warning("Unexpected Reality Defender error: %s", type(exc).__name__)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error=f"Reality Defender failed ({type(exc).__name__}).",
                latency_ms=elapsed_ms,
            )

        finally:
            if rd is not None:
                try:
                    await rd.cleanup()
                except Exception as cleanup_exc:  # pragma: no cover - defensive guard
                    logger.debug("Reality Defender cleanup error: %s", cleanup_exc)
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError as unlink_exc:  # pragma: no cover
                    logger.debug("Failed to remove temp file %s: %s", temp_path, unlink_exc)
