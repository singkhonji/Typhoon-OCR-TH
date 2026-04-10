"""Image / PDF preprocessing for OCR input — true page-by-page streaming.

Yields one (JPEG bytes, mime) tuple at a time so the caller can OCR and write
each page before the next one is loaded. Peak RAM = O(1 page), not O(N pages).

Each image is:
  - Converted to RGB
  - Auto-oriented via EXIF (for photos)
  - Resized so the LONGEST dimension <= IMAGE_TARGET_WIDTH, snapped to multiples
    of 112 (required by Qwen2.5-VL / Typhoon OCR 1.5 to avoid GGML assertions)
  - Encoded as JPEG quality 95
"""

import io
import subprocess
from pathlib import Path
from typing import Generator, Tuple

from PIL import Image, ExifTags
from pdf2image import convert_from_path

from core.config import settings
from core.logger import get_logger

logger = get_logger(__name__)

JPEG_MIME = "image/jpeg"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _auto_orient(img: Image.Image) -> Image.Image:
    """Rotate image according to EXIF orientation tag."""
    try:
        exif = img._getexif()
        if exif is None:
            return img
        orient_tag = next(
            (k for k, v in ExifTags.TAGS.items() if v == "Orientation"), None
        )
        if orient_tag is None or orient_tag not in exif:
            return img
        rotation_map = {3: 180, 6: 270, 8: 90}
        degrees = rotation_map.get(exif[orient_tag])
        if degrees:
            img = img.rotate(degrees, expand=True)
    except Exception:
        pass
    return img


# Qwen2.5-VL MRope requires (H/28) % 4 == 0 and (W/28) % 4 == 0,
# so both dims must be divisible by 112 (= 28 × 4).
# Snapping to 56 is insufficient — e.g. 840/28=30, 30%4=2 → GGML_ASSERT.
_SNAP = 112


def _round_to_multiple(n: int, multiple: int = _SNAP) -> int:
    """Round n DOWN to nearest multiple (min = multiple)."""
    return max(multiple, (n // multiple) * multiple)


def _resize_and_snap(img: Image.Image, max_dim: int) -> Image.Image:
    """Resize longest dim <= max_dim, then snap both sides to multiples of 112."""
    longest = max(img.width, img.height)
    if longest > max_dim:
        scale = max_dim / longest
        new_w = max(1, int(img.width * scale))
        new_h = max(1, int(img.height * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)
    w56 = _round_to_multiple(img.width)
    h56 = _round_to_multiple(img.height)
    if w56 != img.width or h56 != img.height:
        img = img.resize((w56, h56), Image.LANCZOS)
    return img


def _to_jpeg_bytes(img: Image.Image, quality: int = 95) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def _process_pil(img: Image.Image) -> Tuple[bytes, str]:
    """Convert a single PIL image to a (JPEG bytes, mime) tuple."""
    if img.mode != "RGB":
        img = img.convert("RGB")
    img = _resize_and_snap(img, settings.image_target_width)
    return _to_jpeg_bytes(img), JPEG_MIME


# ── Page count ────────────────────────────────────────────────────────────────

def count_pages(file_path: Path) -> int:
    """Return the number of pages in a PDF, or 1 for image files."""
    if file_path.suffix.lower() != ".pdf":
        return 1
    try:
        result = subprocess.run(
            ["pdfinfo", str(file_path)],
            capture_output=True, text=True, timeout=30,
        )
        for line in result.stdout.splitlines():
            if line.lower().startswith("pages:"):
                return int(line.split(":")[1].strip())
    except Exception as e:
        logger.warning(f"pdfinfo failed ({e}), page count unknown")
    return 0   # 0 = unknown, orchestrator will update as pages arrive


# ── Streaming generator ───────────────────────────────────────────────────────

def preprocess_pages(file_path: Path) -> Generator[Tuple[bytes, str], None, None]:
    """Yield (JPEG bytes, mime) for each page, one at a time.

    For PDFs, renders one page per iteration — the previous page's PIL image
    and JPEG bytes are eligible for GC before the next page is loaded.
    RAM stays O(1 page) regardless of document length.
    """
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        total = count_pages(file_path)
        if total == 0:
            # Fallback: convert all at once (unknown page count)
            logger.warning(f"Unknown page count for {file_path.name}, converting all at once")
            all_pages = convert_from_path(str(file_path), dpi=300)
            total = len(all_pages)
            for i, pil_img in enumerate(all_pages, start=1):
                logger.debug(f"  preprocess page {i}/{total}")
                yield _process_pil(pil_img)
                del pil_img
        else:
            logger.info(f"PDF: {file_path.name} — {total} page(s)")
            for page_num in range(1, total + 1):
                logger.debug(f"  preprocess page {page_num}/{total}")
                # Render exactly one page to keep RAM at O(1 page)
                pages = convert_from_path(
                    str(file_path),
                    dpi=300,
                    first_page=page_num,
                    last_page=page_num,
                )
                pil_img = pages[0]
                yield _process_pil(pil_img)
                del pil_img, pages   # explicit release before next iteration
    else:
        logger.info(f"Image: {file_path.name}")
        pil_img = Image.open(file_path)
        pil_img = _auto_orient(pil_img)
        yield _process_pil(pil_img)
