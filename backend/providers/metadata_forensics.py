from __future__ import annotations

import asyncio
import io
import time
import numpy as np
from PIL import ExifTags, Image

from providers.base import DetectorProvider, ProviderResult, ProviderSignal

_AI_METADATA_MARKERS = (
    "stable diffusion",
    "automatic1111",
    "comfyui",
    "midjourney",
    "dall-e",
    "dalle",
    "invokeai",
    "novelai",
    "firefly",
    "leonardo",
    "flux",
    "ideogram",
    "dreamstudio",
)
_EDITOR_MARKERS = (
    "photoshop",
    "lightroom",
    "gimp",
    "canva",
    "affinity",
    "snapseed",
    "pixelmator",
    "capture one",
)


class MetadataForensicsProvider(DetectorProvider):
    """Pillow + NumPy forensic analyzer (EXIF, ELA, noise & edge texture statistics).

    Designed strictly as supporting evidence alongside vision detectors.
    """

    name = "forensics"
    enabled = True

    def _collect_text_metadata(self, img: Image.Image) -> dict[str, str]:
        fields: dict[str, str] = {}
        exif = img.getexif()
        if exif:
            for tag_id, value in exif.items():
                tag_name = str(ExifTags.TAGS.get(tag_id, tag_id))
                fields[tag_name] = str(value)

        for key, value in img.info.items():
            if isinstance(value, (str, bytes)):
                text = value.decode("utf-8", errors="ignore") if isinstance(value, bytes) else value
                fields[str(key)] = text
        return fields

    def _analyze_sync(self, image_bytes: bytes) -> tuple[float, list[ProviderSignal]]:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.load()
            has_exif = bool(img.getexif() and len(img.getexif()) > 0)
            metadata_fields = self._collect_text_metadata(img)
            rgb = img.convert("RGB")

        # Resize large images for fast, consistent signal statistics (max 1024px side)
        max_side = 1024
        if max(rgb.size) > max_side:
            scale = max_side / max(rgb.size)
            new_size = (max(64, int(rgb.width * scale)), max(64, int(rgb.height * scale)))
            work_img = rgb.resize(new_size, Image.Resampling.BILINEAR)
        else:
            work_img = rgb

        signals: list[ProviderSignal] = []
        score_delta = 0.0
        base_score = 0.45

        # 1. Metadata / EXIF / generator tags
        joined_meta = " ".join(f"{k}: {v}" for k, v in metadata_fields.items()).lower()
        has_sd_prompt_blob = "steps:" in joined_meta and "sampler:" in joined_meta
        matched_ai_tag = next((m for m in _AI_METADATA_MARKERS if m in joined_meta), None)
        matched_editor = next((m for m in _EDITOR_MARKERS if m in joined_meta), None)
        has_camera = bool(metadata_fields.get("Make") or metadata_fields.get("Model"))

        if matched_ai_tag or has_sd_prompt_blob:
            score_delta += 0.44
            tag_label = matched_ai_tag.title() if matched_ai_tag else "AI generation parameters"
            signals.append(
                ProviderSignal(
                    title="AI generator metadata found in file",
                    detail=(
                        f"Embedded file headers reference {tag_label}. "
                        "Text tags can be stripped or edited, so this is checked alongside pixels."
                    ),
                    direction="ai",
                    strength=0.95,
                )
            )
        elif has_camera:
            score_delta -= 0.14
            camera_label = f"{metadata_fields.get('Make', '')} {metadata_fields.get('Model', '')}".strip()
            signals.append(
                ProviderSignal(
                    title="Camera details recorded in metadata",
                    detail=(
                        f"File EXIF includes camera hardware info ({camera_label}). "
                        "Note that EXIF can be copied or removed, so it is supporting evidence only."
                    ),
                    direction="real",
                    strength=0.65,
                )
            )
        elif matched_editor:
            score_delta += 0.06
            signals.append(
                ProviderSignal(
                    title="Photo editing software tag found",
                    detail=(
                        f"Metadata references editing software ({matched_editor.title()}), which "
                        "appears in both edited real photos and exported graphics."
                    ),
                    direction="neutral",
                    strength=0.45,
                )
            )
        elif not has_exif:
            score_delta += 0.06
            signals.append(
                ProviderSignal(
                    title="No camera data found in file",
                    detail=(
                        "This file has no EXIF camera or lens records. AI tools omit EXIF, though "
                        "messaging apps and screenshots also strip camera data from real photos."
                    ),
                    direction="ai",
                    strength=0.35,
                )
            )

        # 2. Error Level Analysis (ELA) via in-memory JPEG re-encode
        ela_buf = io.BytesIO()
        work_img.save(ela_buf, format="JPEG", quality=90)
        ela_buf.seek(0)
        with Image.open(ela_buf) as recomp_img:
            recomp_arr = np.asarray(recomp_img.convert("RGB"), dtype=np.float32)
        orig_arr = np.asarray(work_img, dtype=np.float32)

        ela_diff = np.abs(orig_arr - recomp_arr)
        ela_gray = ela_diff.mean(axis=2)
        mean_ela = float(ela_gray.mean())
        p95_ela = float(np.percentile(ela_gray, 95))

        # Blockwise ELA variance (16x16 blocks)
        h, w = ela_gray.shape
        bh, bw = (h // 16) * 16, (w // 16) * 16
        block_cv = 0.0
        if bh >= 32 and bw >= 32:
            blocks = ela_gray[:bh, :bw].reshape(bh // 16, 16, bw // 16, 16).mean(axis=(1, 3))
            block_mean = float(blocks.mean())
            block_cv = float(blocks.std() / (block_mean + 1e-6))

        if block_cv > 0.95 and p95_ela > max(8.0, mean_ela * 2.8):
            score_delta += 0.14
            signals.append(
                ProviderSignal(
                    title="Uneven compression error levels",
                    detail=(
                        "Re-compression testing showed noticeable differences between regions, "
                        "which can occur when parts of an image are spliced, painted in, or heavily retouched."
                    ),
                    direction="ai",
                    strength=0.7,
                )
            )
        elif mean_ela < 1.35:
            score_delta += 0.07
            signals.append(
                ProviderSignal(
                    title="Very uniform low-detail compression",
                    detail=(
                        "Re-compression produced unusually low pixel variation across the frame, "
                        "common in clean synthetic renders or heavily re-saved web images."
                    ),
                    direction="neutral",
                    strength=0.45,
                )
            )
        else:
            score_delta -= 0.06
            signals.append(
                ProviderSignal(
                    title="Consistent compression across frame",
                    detail=(
                        "Error-level analysis found balanced compression residuals across regions, "
                        "matching a single-pass export or un-spliced photo."
                    ),
                    direction="real",
                    strength=0.5,
                )
            )

        # 3. Noise & Surface Smoothness (Laplacian high-pass residual on luminance)
        luma = 0.299 * orig_arr[:, :, 0] + 0.587 * orig_arr[:, :, 1] + 0.114 * orig_arr[:, :, 2]
        if luma.shape[0] >= 32 and luma.shape[1] >= 32:
            lap = (
                4.0 * luma[1:-1, 1:-1]
                - luma[:-2, 1:-1]
                - luma[2:, 1:-1]
                - luma[1:-1, :-2]
                - luma[1:-1, 2:]
            )
            lh, lw = (lap.shape[0] // 16) * 16, (lap.shape[1] // 16) * 16
            if lh >= 16 and lw >= 16:
                patches = lap[:lh, :lw].reshape(lh // 16, 16, lw // 16, 16)
                patch_stds = patches.std(axis=(1, 3))
                # Ignore dead-flat clipped areas (< 0.2) to focus on textured/skin/surface midtones
                active = patch_stds[patch_stds > 0.2]
                median_noise = float(np.median(active)) if active.size > 0 else float(patch_stds.mean())
                p10_noise = float(np.percentile(patch_stds, 15))

                if median_noise < 3.2 or p10_noise < 0.9:
                    score_delta += 0.12
                    signals.append(
                        ProviderSignal(
                            title="Unusually smooth surface textures",
                            detail=(
                                "Fine pixel grain is unusually low in mid-tone regions. Diffusion models and "
                                "heavy beauty/denoise filters often smooth away natural sensor micro-texture."
                            ),
                            direction="ai",
                            strength=0.65,
                        )
                    )
                elif median_noise > 6.5:
                    score_delta -= 0.08
                    signals.append(
                        ProviderSignal(
                            title="Natural high-frequency sensor grain",
                            detail=(
                                "Fine-scale noise distribution across surfaces aligns with typical camera "
                                "sensor grain rather than overly smoothed synthetic textures."
                            ),
                            direction="real",
                            strength=0.55,
                        )
                    )

        # 4. Edge transition & lighting gradient check
        if luma.shape[0] >= 32 and luma.shape[1] >= 32:
            gx = np.abs(luma[:, 1:] - luma[:, :-1])
            gy = np.abs(luma[1:, :] - luma[:-1, :])
            edge_energy = float(0.5 * (np.percentile(gx, 98) + np.percentile(gy, 98)))
            bg_energy = float(0.5 * (np.median(gx) + np.median(gy))) + 1e-6
            edge_ratio = edge_energy / bg_energy
            if edge_ratio > 26.0:
                score_delta += 0.08
                signals.append(
                    ProviderSignal(
                        title="Sharp edge contrast against smooth areas",
                        detail=(
                            "Edge transitions are disproportionately sharp relative to surrounding tones, "
                            "which can indicate compositing, upscaling, or synthetic lighting."
                        ),
                        direction="ai",
                        strength=0.5,
                    )
                )
            elif 4.0 <= edge_ratio <= 18.0:
                score_delta -= 0.04
                signals.append(
                    ProviderSignal(
                        title="Balanced lighting and edge falloff",
                        detail=(
                            "Edge sharpness and tonal gradients transition smoothly across objects "
                            "without abrupt boundary halos."
                        ),
                        direction="real",
                        strength=0.4,
                    )
                )

        max_cap = 0.92 if (matched_ai_tag or has_sd_prompt_blob) else 0.80
        final_score = max(0.15, min(max_cap, base_score + score_delta))
        return round(final_score, 4), signals

    async def analyze(self, image_bytes: bytes) -> ProviderResult:
        started = time.perf_counter()
        try:
            score, signals = await asyncio.to_thread(self._analyze_sync, image_bytes)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return ProviderResult(
                name=self.name,
                score=score,
                status="ok",
                signals=signals,
                latency_ms=elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return ProviderResult(
                name=self.name,
                score=0.5,
                status="failed",
                error=f"Forensic inspection failed ({type(exc).__name__})",
                latency_ms=elapsed_ms,
            )
