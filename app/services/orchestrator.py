"""Job orchestrator — runs the full OCR pipeline as a background task."""

import asyncio
import io
from pathlib import Path

from PIL import Image

from core.config import settings
from core.job_store import JobStatus, get_job, set_completed, set_failed, update_job
from core.logger import get_logger
from generators.markdown_generator import MarkdownWriter
from generators.pdf_generator import markdown_to_pdf
from services.image_extractor import ImageRecord, extract_images_from_pdf
from services.ocr_client import ocr_client
from services.preprocessor import _round_to_multiple, _to_jpeg_bytes, count_pages, preprocess_pages

logger = get_logger(__name__)


async def _ocr_with_retry(img_bytes: bytes, mime: str) -> str:
    """Attempt OCR; on GGML dimension assertion retry once at half resolution."""
    try:
        return await ocr_client.ocr_image(img_bytes, mime=mime)
    except Exception as exc:
        if "GGML_ASSERT" not in str(exc):
            raise
        logger.warning("GGML dimension assertion — retrying at 50% resolution")

        def _shrink() -> bytes:
            img = Image.open(io.BytesIO(img_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")
            w, h = img.size
            small = img.resize(
                (_round_to_multiple(w // 2), _round_to_multiple(h // 2)),
                Image.LANCZOS,
            )
            return _to_jpeg_bytes(small)

        small_bytes = await asyncio.to_thread(_shrink)
        return await ocr_client.ocr_image(small_bytes, mime=mime)


# Sentinel to signal generator exhaustion across thread-executor boundary.
# StopIteration cannot be stored in an asyncio Future (TypeError), so we use
# a sentinel value instead of letting next() raise.
_EXHAUSTED = object()


def _safe_next(gen):
    """Advance a sync generator; return _EXHAUSTED instead of raising StopIteration."""
    try:
        return next(gen)
    except StopIteration:
        return _EXHAUSTED


async def process_job(job_id: str, file_path: Path) -> None:
    """Full OCR pipeline for a single uploaded file.

    Streaming design: preprocess 1 page → OCR → write → GC → next page.
    Peak RAM is O(1 page), not O(N pages).

    Steps:
      1. Count pages (pdfinfo) and set total_pages in job store
      2. For each page: preprocess → OCR → write to .md — then release memory
      3. Convert Markdown → DOCX → PDF via LibreOffice
      4. Mark job completed (or failed on any error)
    """
    logger.info(f"[{job_id}] Starting pipeline for {file_path.name}")
    update_job(job_id, status=JobStatus.PROCESSING)

    try:
        # ── 1. Page count (non-blocking) ───────────────────────────────────────
        total = await asyncio.to_thread(count_pages, file_path)
        if total:
            update_job(job_id, total_pages=total)
            logger.info(f"[{job_id}] {total} page(s) detected")

        # ── 2 + 3. Preprocess → OCR → write, one page at a time ───────────────
        job = get_job(job_id)
        source_stem = Path(job["filename"]).stem   # e.g. "หนังสือการออกแบบไฟฟ้า"
        output_dir = settings.output_dir / job_id
        output_dir.mkdir(parents=True, exist_ok=True)

        # ── 2. Extract embedded raster images from PDF (non-blocking) ──────────
        image_manifest: dict[int, list[ImageRecord]] = {}
        if file_path.suffix.lower() == ".pdf":
            logger.info(f"[{job_id}] Extracting embedded images…")
            image_manifest = await asyncio.to_thread(
                extract_images_from_pdf, file_path, output_dir
            )
            logger.info(f"[{job_id}] Image manifest: {sum(len(v) for v in image_manifest.values())} image(s) on {len(image_manifest)} page(s)")

        with MarkdownWriter(
            source_stem,
            output_dir,
            source_filename=job["filename"],
            model=settings.ollama_model,
            total_pages=total,
            image_manifest=image_manifest,
        ) as writer:
            idx = 0
            # Drive the sync generator one step at a time via run_in_executor so
            # the event loop stays responsive while poppler renders each page.
            loop = asyncio.get_event_loop()
            gen = preprocess_pages(file_path)

            while True:
                result = await loop.run_in_executor(None, _safe_next, gen)
                if result is _EXHAUSTED:
                    break
                img_bytes, mime = result

                idx += 1
                if not total:
                    update_job(job_id, total_pages=idx)   # unknown total, count up

                logger.info(f"[{job_id}] OCR page {idx}" + (f"/{total}" if total else ""))
                md_page = await _ocr_with_retry(img_bytes, mime=mime)

                # write page and flush — img_bytes goes out of scope here
                writer.write_page(md_page, idx)
                del img_bytes, md_page
                update_job(job_id, completed_pages=idx)

            md_path = writer.path

        # ── 4. Generate PDF — same stem as source file ─────────────────────────
        pdf_path = output_dir / f"{source_stem}.pdf"
        logger.info(f"[{job_id}] Generating PDF…")
        await asyncio.to_thread(markdown_to_pdf, md_path, pdf_path, job_id)

        # ── 5. Mark completed ──────────────────────────────────────────────────
        set_completed(job_id, str(md_path), str(pdf_path))
        logger.info(f"[{job_id}] Completed ✓")

    except Exception as exc:
        logger.exception(f"[{job_id}] Pipeline failed: {exc}")
        set_failed(job_id, str(exc))
