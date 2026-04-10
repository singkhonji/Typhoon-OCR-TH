"""PDF embedded-image extractor using PyMuPDF.

Extracts raster images (XObjects) from each page of a PDF and saves them
to an `images/` sub-directory under `output_dir`.  Returns a manifest
mapping 0-indexed page numbers to the ordered list of ImageRecord objects
that were saved, so callers can correlate them with `<figure>` tags in
OCR output (which appear in order on each page).

Limitations:
- Vector-only figures (e.g. AutoCAD line-art) have no XObject and will not
  produce an ImageRecord.  The upstream `<figure>` text description is the
  fallback for those regions.
- Tiny images (< MIN_SIZE pixels on either axis) are treated as decorative
  artifacts (bullets, borders, logos) and are skipped.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)

# Skip images whose width OR height is narrower than this (pixels).
# This filters out thin rule lines, small icons, and page decorations.
MIN_SIZE = 50


@dataclass
class ImageRecord:
    """Metadata for a single extracted image."""

    page_num: int        # 0-indexed
    index: int           # 0-indexed order within the page
    path: Path           # absolute path to the saved image file
    width: int
    height: int
    ext: str             # e.g. "png", "jpeg"


def extract_images_from_pdf(
    pdf_path: Path,
    output_dir: Path,
    min_size: int = MIN_SIZE,
) -> dict[int, list[ImageRecord]]:
    """Extract all raster images from *pdf_path* and save them under *output_dir/images/*.

    Returns a dict keyed by 0-indexed page number, each value being an
    ordered list of ImageRecord objects for that page.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        logger.warning("PyMuPDF not installed — image extraction skipped")
        return {}

    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[int, list[ImageRecord]] = {}
    seen_hashes: set[str] = set()   # de-duplicate identical images across pages

    doc = fitz.open(str(pdf_path))
    try:
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_images: list[ImageRecord] = []
            fig_index = 0

            for img_info in page.get_images(full=True):
                xref = img_info[0]
                try:
                    img_dict = doc.extract_image(xref)
                except Exception as exc:
                    logger.debug(f"Page {page_idx}: xref {xref} extract failed: {exc}")
                    continue

                width: int = img_dict.get("width", 0)
                height: int = img_dict.get("height", 0)
                img_bytes: bytes = img_dict.get("image", b"")
                ext: str = img_dict.get("ext", "png")

                if not img_bytes:
                    continue
                if width < min_size or height < min_size:
                    logger.debug(
                        f"Page {page_idx}: skipping {width}x{height} image (too small)"
                    )
                    continue

                # De-duplicate: same raw bytes = same image (e.g. repeated logo)
                digest = hashlib.md5(img_bytes).hexdigest()  # noqa: S324 (non-crypto use)
                if digest in seen_hashes:
                    logger.debug(f"Page {page_idx}: duplicate image skipped (md5={digest[:8]})")
                    continue
                seen_hashes.add(digest)

                # Normalise extension
                if ext == "jpx":
                    ext = "png"

                filename = f"page_{page_idx + 1:03d}_fig_{fig_index + 1:02d}.{ext}"
                img_path = images_dir / filename

                img_path.write_bytes(img_bytes)
                record = ImageRecord(
                    page_num=page_idx,
                    index=fig_index,
                    path=img_path,
                    width=width,
                    height=height,
                    ext=ext,
                )
                page_images.append(record)
                fig_index += 1
                logger.debug(
                    f"Page {page_idx + 1}: saved {filename} ({width}x{height})"
                )

            if page_images:
                manifest[page_idx] = page_images
    finally:
        total_pages_in_doc = len(doc)
        doc.close()

    total_images = sum(len(v) for v in manifest.values())
    logger.info(
        f"Image extraction: {total_images} image(s) across {total_pages_in_doc} page(s) "
        f"saved to {images_dir}"
    )
    return manifest
