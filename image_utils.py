"""Session-scoped image validation, EXIF correction, rotation, positioning, and cleanup."""

from io import BytesIO
from pathlib import Path
import shutil
import tempfile
import uuid

from PIL import Image, ImageEnhance, ImageOps

from config import MAX_IMAGE_BYTES, SUPPORTED_IMAGE_EXTS


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails format, size, or decoding checks."""


def create_session_temp_dir() -> Path:
    """Create an isolated temporary directory for the current visitor session."""
    return Path(tempfile.mkdtemp(prefix="elna_cv_sess_"))


def cleanup_session_temp_dir(temp_dir: Path | str | None) -> None:
    """Safely remove all temporary files for the current session."""
    if not temp_dir:
        return
    p = Path(temp_dir)
    if p.exists() and p.is_dir():
        shutil.rmtree(p, ignore_errors=True)


def validate_image_bytes(filename: str, data: bytes) -> Image.Image:
    """Validate extension, byte size, and decode image with EXIF orientation applied."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_IMAGE_EXTS:
        raise ImageValidationError(
            f"Unsupported image format '{ext}'. Please upload JPEG, PNG, or WebP."
        )
    if len(data) > MAX_IMAGE_BYTES:
        mb = len(data) / (1024 * 1024)
        raise ImageValidationError(
            f"Image '{filename}' is {mb:.1f} MB, exceeding the 15 MB limit."
        )
    if not data:
        raise ImageValidationError("Uploaded image file is empty.")

    try:
        img = Image.open(BytesIO(data))
        img.load()
        img = ImageOps.exif_transpose(img)
    except Exception as exc:
        raise ImageValidationError(f"Could not decode image '{filename}': {exc}") from exc

    return img


def _flatten_alpha(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def apply_adjustments(
    img: Image.Image,
    rotation: int = 0,
    zoom: float = 1.0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    enhance_readability: bool = False,
) -> Image.Image:
    """Apply rotation, zoom/pan positioning, and optional readability contrast."""
    out = _flatten_alpha(img)

    rot = int(rotation) % 360
    if rot != 0:
        out = out.rotate(-rot, expand=True, resample=Image.Resampling.BICUBIC)

    zoom = max(1.0, min(float(zoom), 3.0))
    if zoom > 1.001:
        w, h = out.size
        crop_w = int(round(w / zoom))
        crop_h = int(round(h / zoom))
        max_dx = max(0, (w - crop_w) // 2)
        max_dy = max(0, (h - crop_h) // 2)
        cx = w // 2 + int(round(max(-1.0, min(1.0, offset_x)) * max_dx))
        cy = h // 2 + int(round(max(-1.0, min(1.0, offset_y)) * max_dy))
        left = max(0, min(w - crop_w, cx - crop_w // 2))
        top = max(0, min(h - crop_h, cy - crop_h // 2))
        out = out.crop((left, top, left + crop_w, top + crop_h))

    if enhance_readability:
        out = ImageEnhance.Contrast(out).enhance(1.12)
        out = ImageEnhance.Sharpness(out).enhance(1.15)

    return out


def save_temp_worker_image(
    filename: str,
    raw_bytes: bytes,
    role: str,
    session_dir: Path,
    rotation: int = 0,
    zoom: float = 1.0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    enhance_readability: bool = False,
) -> Path:
    """Process and save a worker photo into the session's private temporary directory."""
    img = validate_image_bytes(filename, raw_bytes)
    processed = apply_adjustments(
        img,
        rotation=rotation,
        zoom=zoom,
        offset_x=offset_x,
        offset_y=offset_y,
        enhance_readability=enhance_readability,
    )

    max_dim = 1800 if role == "passport" else 1400
    if max(processed.size) > max_dim:
        processed.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    session_dir.mkdir(parents=True, exist_ok=True)
    out_path = session_dir / f"{role}_{uuid.uuid4().hex[:8]}.jpg"
    processed.save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path
