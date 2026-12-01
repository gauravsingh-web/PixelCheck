from __future__ import annotations

import io
from PIL import ExifTags, Image, UnidentifiedImageError

from schemas import ImageMetadata

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000  # Guard against decompression bombs (~40 MP)


class ImageValidationError(Exception):
    """Domain error raised for invalid, unsupported, oversized, or corrupt images."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _detect_magic_format(data: bytes) -> str | None:
    """Inspect leading magic bytes rather than trusting filenames or MIME headers."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def _clean_text(value: object, max_len: int = 80) -> str:
    text = str(value).replace("\x00", "").strip()
    if len(text) > max_len:
        return text[: max_len - 1] + "…"
    return text


def _build_exif_summary(img: Image.Image) -> tuple[bool, str]:
    exif = img.getexif()
    has_exif = bool(exif and len(exif) > 0)

    tag_map: dict[str, str] = {}
    if has_exif:
        for tag_id, raw_val in exif.items():
            tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
            cleaned = _clean_text(raw_val)
            if cleaned:
                tag_map[str(tag_name)] = cleaned

    parts: list[str] = []
    make = tag_map.get("Make", "")
    model = tag_map.get("Model", "")
    if make or model:
        camera = model if make and model.lower().startswith(make.lower()) else f"{make} {model}".strip()
        parts.append(f"Camera: {camera}")

    date_taken = tag_map.get("DateTimeOriginal") or tag_map.get("DateTime")
    if date_taken:
        parts.append(f"Date: {date_taken}")

    software = tag_map.get("Software") or _clean_text(img.info.get("Software", ""))
    if software:
        parts.append(f"Software: {software}")

    if not parts:
        # Check PNG text chunks for non-EXIF software/generator metadata
        png_keys = [k for k in ("Software", "parameters", "Comment", "Description", "Source") if img.info.get(k)]
        if png_keys and not has_exif:
            return False, f"No camera EXIF found; embedded file tags present ({', '.join(png_keys[:3])})"
        if has_exif:
            return True, f"EXIF container present ({len(exif)} fields, no camera model recorded)"
        return False, "No camera EXIF metadata found in file"

    return has_exif, " · ".join(parts)


def validate_and_inspect_image(image_bytes: bytes, max_bytes: int = 10 * 1024 * 1024) -> ImageMetadata:
    """Validate uploaded bytes strictly in memory and extract safe image metadata."""
    if not image_bytes:
        raise ImageValidationError(
            code="EMPTY_FILE",
            message="The uploaded file is empty. Please select a JPG, PNG, or WEBP image.",
            status_code=400,
        )

    if len(image_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ImageValidationError(
            code="FILE_TOO_LARGE",
            message=f"This file is larger than the {max_mb} MB limit. Please upload a smaller image.",
            status_code=413,
        )

    magic_fmt = _detect_magic_format(image_bytes)
    if magic_fmt not in ALLOWED_FORMATS:
        raise ImageValidationError(
            code="UNSUPPORTED_TYPE",
            message="Unsupported file format. Please upload a valid JPG, PNG, or WEBP image.",
            status_code=415,
        )

    previous_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        # Pass 1: verify structural integrity of container/headers
        with Image.open(io.BytesIO(image_bytes)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in ALLOWED_FORMATS or fmt != magic_fmt:
                raise ImageValidationError(
                    code="UNSUPPORTED_TYPE",
                    message="Unsupported file format. Please upload a valid JPG, PNG, or WEBP image.",
                    status_code=415,
                )
            probe.verify()

        # Pass 2: decode full pixel stream and read metadata
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.load()
            width, height = img.size
            if width < 1 or height < 1:
                raise ImageValidationError(
                    code="CORRUPTED_FILE",
                    message="This image has invalid dimensions and could not be analyzed.",
                    status_code=400,
                )
            has_exif, exif_summary = _build_exif_summary(img)
            return ImageMetadata(
                width=width,
                height=height,
                format=fmt,
                sizeBytes=len(image_bytes),
                hasExif=has_exif,
                exifSummary=exif_summary,
            )
    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            code="IMAGE_TOO_LARGE_DIMENSIONS",
            message="This image's pixel dimensions are too large to inspect safely.",
            status_code=413,
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            code="CORRUPTED_FILE",
            message="We could not read this image file. It may be corrupted or incomplete.",
            status_code=400,
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous_max_pixels
