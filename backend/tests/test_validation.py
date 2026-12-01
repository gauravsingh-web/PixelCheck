import io
import pytest
from PIL import Image

from image_utils import ImageValidationError, validate_and_inspect_image


def _make_image_bytes(fmt: str, size: tuple[int, int] = (120, 90), with_exif: bool = False) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(120, 145, 130))
    if with_exif and fmt == "JPEG":
        exif = img.getexif()
        exif[271] = "Fujifilm"  # Make
        exif[272] = "X-T5"      # Model
        img.save(buf, format=fmt, exif=exif)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def test_accepts_valid_jpeg_png_webp():
    for fmt in ("JPEG", "PNG", "WEBP"):
        raw = _make_image_bytes(fmt, size=(160, 100))
        meta = validate_and_inspect_image(raw)
        assert meta.format == fmt
        assert meta.width == 160
        assert meta.height == 100
        assert meta.sizeBytes == len(raw)
        assert meta.hasExif is False


def test_extracts_exif_camera_metadata():
    raw = _make_image_bytes("JPEG", with_exif=True)
    meta = validate_and_inspect_image(raw)
    assert meta.hasExif is True
    assert "Fujifilm" in meta.exifSummary
    assert "X-T5" in meta.exifSummary


def test_rejects_empty_file():
    with pytest.raises(ImageValidationError) as exc:
        validate_and_inspect_image(b"")
    assert exc.value.code == "EMPTY_FILE"
    assert exc.value.status_code == 400


def test_rejects_oversized_file():
    raw = _make_image_bytes("PNG")
    with pytest.raises(ImageValidationError) as exc:
        validate_and_inspect_image(raw, max_bytes=len(raw) - 1)
    assert exc.value.code == "FILE_TOO_LARGE"
    assert exc.value.status_code == 413


def test_rejects_non_image_or_spoofed_extension_content():
    fake_jpg = b"<html><body>Not an image</body></html>"
    with pytest.raises(ImageValidationError) as exc:
        validate_and_inspect_image(fake_jpg)
    assert exc.value.code == "UNSUPPORTED_TYPE"
    assert exc.value.status_code == 415


def test_rejects_disallowed_image_format_gif():
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), color=(10, 20, 30)).save(buf, format="GIF")
    with pytest.raises(ImageValidationError) as exc:
        validate_and_inspect_image(buf.getvalue())
    assert exc.value.code == "UNSUPPORTED_TYPE"
    assert exc.value.status_code == 415


def test_rejects_corrupted_truncated_jpeg():
    valid = _make_image_bytes("JPEG", size=(200, 200))
    truncated = valid[: len(valid) // 3]
    with pytest.raises(ImageValidationError) as exc:
        validate_and_inspect_image(truncated)
    assert exc.value.code == "CORRUPTED_FILE"
    assert exc.value.status_code == 400
