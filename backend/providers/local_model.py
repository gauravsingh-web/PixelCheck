from __future__ import annotations

import asyncio
import io
import logging
import threading
import time
from typing import Any

from PIL import Image

from providers.base import DetectorProvider, ProviderResult, ProviderSignal

logger = logging.getLogger(__name__)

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

    # Fallback if a model uses opaque labels like LABEL_0 / LABEL_1
    if len(label_scores) >= 2:
        return max(0.0, min(1.0, float(label_scores[0][1])))
    return 0.5


class LocalModelProvider(DetectorProvider):
    """Hugging Face image-classification detector loaded once and run in-memory."""

    name = "local"

    def __init__(self, model_id: str, enabled: bool = True) -> None:
        self.model_id = model_id
        self.enabled = enabled
        self._processor: Any = None
        self._model: Any = None
        self._load_error: str | None = None
        self._lock = threading.Lock()

    @property
    def is_ready(self) -> bool:
        return self.enabled and self._model is not None and self._processor is not None

    @property
    def status_detail(self) -> str:
        if not self.enabled:
            return "Disabled (ENABLE_LOCAL_MODEL=false)"
        if self._load_error:
            return f"Load error: {self._load_error}"
        if self.is_ready:
            return f"Loaded {self.model_id}"
        return f"Lazy-load pending ({self.model_id})"

    def _ensure_loaded(self) -> None:
        if self._model is not None and self._processor is not None:
            return
        with self._lock:
            if self._model is not None and self._processor is not None:
                return
            try:
                import torch
                from transformers import AutoImageProcessor, AutoModelForImageClassification

                logger.info("Loading local Hugging Face model: %s", self.model_id)
                processor = AutoImageProcessor.from_pretrained(self.model_id)
                model = AutoModelForImageClassification.from_pretrained(self.model_id)
                model.eval()
                if torch.cuda.is_available():
                    model = model.to("cuda")
                self._processor = processor
                self._model = model
                self._load_error = None
                logger.info("Local model loaded successfully: %s", self.model_id)
            except Exception as exc:  # pragma: no cover - defensive runtime guard
                self._load_error = type(exc).__name__
                logger.exception("Failed to load local model %s", self.model_id)
                raise

    async def warmup(self) -> None:
        if not self.enabled:
            return
        try:
            await asyncio.to_thread(self._ensure_loaded)
        except Exception:
            # Startup stays resilient even if offline or model download fails
            pass

    def _run_inference_sync(self, image_bytes: bytes) -> float:
        import torch

        self._ensure_loaded()
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb_image = img.convert("RGB")

        inputs = self._processor(images=rgb_image, return_tensors="pt")
        device = next(self._model.parameters()).device
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self._model(**inputs)
            probs = torch.softmax(outputs.logits[0], dim=-1).detach().cpu().tolist()

        id2label = getattr(self._model.config, "id2label", {}) or {}
        label_scores = [
            (str(id2label.get(idx, id2label.get(str(idx), f"LABEL_{idx}"))), float(prob))
            for idx, prob in enumerate(probs)
        ]
        return extract_ai_probability(label_scores)

    def _build_signals(self, score: float) -> list[ProviderSignal]:
        pct = round(score * 100)
        if score >= 0.65:
            return [
                ProviderSignal(
                    title="Visual patterns resemble generated imagery",
                    detail=(
                        f"The vision classifier scored this image at {pct}% toward synthetic "
                        "generation, picking up texture and structural cues seen in AI outputs."
                    ),
                    direction="ai",
                    strength=min(1.0, (score - 0.5) * 2.0),
                )
            ]
        if score <= 0.35:
            real_pct = 100 - pct
            return [
                ProviderSignal(
                    title="Visual structure aligns with camera photos",
                    detail=(
                        f"The vision classifier leaned {real_pct}% toward an ungenerated photograph, "
                        "finding natural proportions and lighting continuity."
                    ),
                    direction="real",
                    strength=min(1.0, (0.5 - score) * 2.0),
                )
            ]
        return [
            ProviderSignal(
                title="Visual classifier saw mixed signals",
                detail=(
                    f"The vision classifier placed this image near the middle ({pct}% synthetic likelihood). "
                    "Heavy compression, filters, or stylized lighting can cause overlap."
                ),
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
                error="Local model disabled",
                latency_ms=0,
            )

        started = time.perf_counter()
        try:
            score = await asyncio.to_thread(self._run_inference_sync, image_bytes)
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
            logger.warning("Local model inference failed: %s", exc)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error="Local vision model could not evaluate this image.",
                latency_ms=elapsed_ms,
            )
