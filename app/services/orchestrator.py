"""Job orchestrator — runs the full OCR pipeline as a background task."""

import asyncio
import io
from pathlib import Path

from PIL import Image

from core.config import settings
from core.job_store import JobStatus, get_job, set_completed, set_failed, update_job
from core.logger import get_logger
from generators.docx_generator import markdown_to_docx
from generators.markdown_generator import MarkdownWriter
from generators.pdf_generator import docx_to_pdf, markdown_to_pdf
from services.image_extractor import ImageRecord, extract_images_from_pdf
from services.ocr_client import ocr_client
from services.preprocessor import _round_to_multiple, _to_jpeg_bytes, count_pages, preprocess_pages

logger = get_logger(__name__)


def _shrink_bytes(img_bytes: bytes, scale: float) -> bytes:
    """Resize image to `scale` fraction of original, snapping to 112-px multiples."""
    img = Image.open(io.BytesIO(img_bytes))
    if img.mode != "RGB":
        img = img.convert("RGB")
    w, h = img.size
    new_w = _round_to_multiple(max(112, int(w * scale)))
    new_h = _round_to_multiple(max(112, int(h * scale)))
    img = img.resize((new_w, new_h), Image.LANCZOS)
    return _to_jpeg_bytes(img)


async def _ocr_with_retry(img_bytes: bytes, mime: str, page_label: str = "") -> str:
    """Attempt OCR; on GGML dimension assertion retry at shrinking resolutions.

    Scale ladder: 100% → 50% → 25% → 12.5%
    If all attempts raise GGML_ASSERT, returns an error-placeholder string
    so the job can continue processing remaining pages instead of failing.
    """
    scales = [1.0, 0.5, 0.25, 0.125]
    last_exc: Exception | None = None

    for scale in scales:
        try:
            if scale == 1.0:
                current_bytes = img_bytes
            else:
                logger.warning(f"GGML assertion{' ' + page_label if page_label else ''} — retrying at {scale:.0%} resolution")
                current_bytes = await asyncio.to_thread(_shrink_bytes, img_bytes, scale)
            return await ocr_client.ocr_image(current_bytes, mime=mime)
        except Exception as exc:
            if "GGML_ASSERT" not in str(exc):
                raise   # non-dimension error — propagate immediately
            last_exc = exc

    # All scale attempts exhausted — skip page rather than crash the job
    logger.error(
        f"GGML_ASSERT persists after all retries{' ' + page_label if page_label else ''}; "
        "inserting placeholder and continuing"
    )
    return f"\n> ⚠️ หน้านี้ไม่สามารถ OCR ได้ (GGML dimension error) — ข้ามหน้านี้\n"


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

                page_label = f"page {idx}" + (f"/{total}" if total else "")
                logger.info(f"[{job_id}] OCR {page_label}")
                md_page = await _ocr_with_retry(img_bytes, mime=mime, page_label=f"[{job_id}] {page_label}")

                # write page and flush — img_bytes goes out of scope here
                writer.write_page(md_page, idx)
                del img_bytes, md_page
                update_job(job_id, completed_pages=idx)

            md_path = writer.path

        # ── 4. Generate requested output formats ──────────────────────────────
        fmts = set(job.get("output_formats") or ["md", "pdf"])
        docx_path: Path | None = None
        pdf_path: Path | None = None

        if "docx" in fmts or "pdf" in fmts:
            docx_path = output_dir / f"{source_stem}.docx"
            logger.info(f"[{job_id}] Generating DOCX…")
            await asyncio.to_thread(markdown_to_docx, md_path, docx_path)

        if "pdf" in fmts and docx_path is not None:
            pdf_path = output_dir / f"{source_stem}.pdf"
            logger.info(f"[{job_id}] Generating PDF…")
            await asyncio.to_thread(docx_to_pdf, docx_path, pdf_path, job_id)
            # Remove intermediate DOCX if user did not request it
            if "docx" not in fmts:
                docx_path.unlink(missing_ok=True)
                docx_path = None

        # ── 5. Mark completed ──────────────────────────────────────────────────
        set_completed(
            job_id,
            md_path=str(md_path) if "md" in fmts else None,
            pdf_path=str(pdf_path) if pdf_path else None,
            docx_path=str(docx_path) if docx_path else None,
        )
        logger.info(f"[{job_id}] Completed ✓ formats={fmts}")

    except Exception as exc:
        logger.exception(f"[{job_id}] Pipeline failed: {exc}")
        set_failed(job_id, str(exc))
