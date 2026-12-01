from __future__ import annotations

import io
import time
from typing import Any
import httpx
from PIL import Image

from providers.base import DetectorProvider, ProviderResult, ProviderSignal
from providers.local_model import extract_ai_probability


def _extract_by_path(payload: Any, path: str) -> Any:
    """Resolve dot-separated paths like 'type.ai_generated' or '0.score'."""
    current = payload
    for segment in [part for part in path.split(".") if part]:
        if isinstance(current, list) and segment.isdigit():
            idx = int(segment)
            current = current[idx]
        elif isinstance(current, dict):
            current = current[segment]
        else:
            raise KeyError(segment)
    return current


class ExternalApiProvider(DetectorProvider):
    """Generic configurable external detection API provider.

    Supports:
      1. Custom HTTP endpoint via EXTERNAL_API_URL + EXTERNAL_API_KEY + EXTERNAL_API_SCORE_PATH
      2. Sightengine AI-image check via SIGHTENGINE_USER + SIGHTENGINE_SECRET
      3. Hugging Face Inference API via HF_API_TOKEN

    Automatically disabled when no credentials are configured.
    """

    name = "external"

    def __init__(
        self,
        *,
        external_api_url: str = "",
        external_api_key: str = "",
        external_api_auth_header: str = "Authorization",
        external_api_auth_prefix: str = "Bearer",
        external_api_score_path: str = "score",
        hf_api_token: str = "",
        hf_model_id: str = "prithivMLmods/deepfake-detector-model-v1",
        sightengine_user: str = "",
        sightengine_secret: str = "",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.external_api_url = external_api_url.strip()
        self.external_api_key = external_api_key.strip()
        self.external_api_auth_header = external_api_auth_header.strip() or "Authorization"
        self.external_api_auth_prefix = external_api_auth_prefix.strip()
        self.external_api_score_path = external_api_score_path.strip() or "score"

        self.hf_api_token = hf_api_token.strip()
        self.hf_model_id = hf_model_id.strip() or "prithivMLmods/deepfake-detector-model-v1"
        self.sightengine_user = sightengine_user.strip()
        self.sightengine_secret = sightengine_secret.strip()
        self._injected_client = http_client

        self.mode = self._detect_mode()
        self.enabled = self.mode is not None

    def _detect_mode(self) -> str | None:
        if self.external_api_url and self.external_api_key:
            return "generic"
        if self.sightengine_user and self.sightengine_secret:
            return "sightengine"
        if self.hf_api_token:
            return "huggingface"
        return None

    @property
    def status_detail(self) -> str:
        if not self.enabled:
            return "Disabled (no external API token/credentials set)"
        return f"Configured ({self.mode})"

    def _guess_mime(self, image_bytes: bytes) -> tuple[str, str]:
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "JPEG").upper()
        if fmt == "PNG":
            return "image.png", "image/png"
        if fmt == "WEBP":
            return "image.webp", "image/webp"
        return "image.jpg", "image/jpeg"

    async def _call_generic(self, client: httpx.AsyncClient, image_bytes: bytes) -> float:
        filename, content_type = self._guess_mime(image_bytes)
        auth_value = (
            f"{self.external_api_auth_prefix} {self.external_api_key}".strip()
            if self.external_api_auth_prefix
            else self.external_api_key
        )
        headers = {self.external_api_auth_header: auth_value}
        response = await client.post(
            self.external_api_url,
            headers=headers,
            files={"file": (filename, image_bytes, content_type)},
        )
        response.raise_for_status()
        payload = response.json()

        # Support standard Hugging Face list response or mapped JSON field path
        if isinstance(payload, list) and payload and isinstance(payload[0], dict) and "label" in payload[0]:
            pairs = [(str(item["label"]), float(item["score"])) for item in payload]
            return extract_ai_probability(pairs)

        raw_score = _extract_by_path(payload, self.external_api_score_path)
        return max(0.0, min(1.0, float(raw_score)))

    async def _call_sightengine(self, client: httpx.AsyncClient, image_bytes: bytes) -> float:
        filename, content_type = self._guess_mime(image_bytes)
        response = await client.post(
            "https://api.sightengine.com/1.0/check.json",
            data={
                "models": "genai",
                "api_user": self.sightengine_user,
                "api_secret": self.sightengine_secret,
            },
            files={"media": (filename, image_bytes, content_type)},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") != "success":
            raise ValueError(payload.get("error", {}).get("message", "Sightengine request unsuccessful"))
        score = float(payload["type"]["ai_generated"])
        return max(0.0, min(1.0, score))

    async def _call_huggingface(self, client: httpx.AsyncClient, image_bytes: bytes) -> float:
        _, content_type = self._guess_mime(image_bytes)
        url = f"https://router.huggingface.co/hf-inference/models/{self.hf_model_id}"
        response = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {self.hf_api_token}",
                "Content-Type": content_type,
            },
            content=image_bytes,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected Hugging Face Inference API payload format.")
        pairs = [(str(item["label"]), float(item["score"])) for item in payload if "label" in item and "score" in item]
        return extract_ai_probability(pairs)

    def _build_signals(self, score: float) -> list[ProviderSignal]:
        pct = round(score * 100)
        provider_label = {
            "sightengine": "Sightengine AI detector",
            "huggingface": "Hugging Face Inference model",
            "generic": "external detection service",
        }.get(self.mode or "generic", "external detection service")

        if score >= 0.65:
            return [
                ProviderSignal(
                    title="External detector flagged synthetic cues",
                    detail=f"The {provider_label} returned a {pct}% likelihood of AI generation.",
                    direction="ai",
                    strength=min(1.0, (score - 0.5) * 2.0),
                )
            ]
        if score <= 0.35:
            return [
                ProviderSignal(
                    title="External detector found low AI signal",
                    detail=f"The {provider_label} returned a {100 - pct}% likelihood of being real.",
                    direction="real",
                    strength=min(1.0, (0.5 - score) * 2.0),
                )
            ]
        return [
            ProviderSignal(
                title="External detector was inconclusive",
                detail=f"The {provider_label} reported a borderline score ({pct}% AI likelihood).",
                direction="neutral",
                strength=0.45,
            )
        ]

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        if not self.enabled:
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error="External API provider is not configured.",
                latency_ms=0,
            )

        started = time.perf_counter()
        try:
            owns_client = self._injected_client is None
            client = self._injected_client or httpx.AsyncClient(timeout=18.0)
            try:
                if self.mode == "generic":
                    score = await self._call_generic(client, image_bytes)
                elif self.mode == "sightengine":
                    score = await self._call_sightengine(client, image_bytes)
                else:
                    score = await self._call_huggingface(client, image_bytes)
            finally:
                if owns_client:
                    await client.aclose()

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return ProviderResult(
                name=self.name,
                score=round(score, 4),
                status="ok",
                signals=self._build_signals(score),
                latency_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error=f"External API call failed ({type(exc).__name__}).",
                latency_ms=elapsed_ms,
            )
