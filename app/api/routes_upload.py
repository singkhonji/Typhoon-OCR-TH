"""File upload endpoint — accepts PDF / image, creates a job, starts processing."""

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from core.config import settings
from core.job_store import create_job
from core.logger import get_logger

logger = get_logger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp"}

router = APIRouter(tags=["upload"])


_ALLOWED_FORMATS = {"md", "pdf", "docx"}


@router.post("/upload")
async def upload_file(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    output_formats: str = Form(default="md,pdf"),
):
    """Upload a single document and start the OCR pipeline in the background."""
    max_bytes = settings.max_file_size_mb * 1024 * 1024

    # Early rejection via Content-Length header — avoids loading oversized bodies into memory
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Limit: {settings.max_file_size_mb} MB",
        )

    # Validate extension
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # Read and validate size
    contents = await file.read()
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(contents) // (1024*1024)} MB). Limit: {settings.max_file_size_mb} MB",
        )

    # Parse and validate output formats
    fmts = [f.strip().lower() for f in output_formats.split(",") if f.strip()]
    fmts = [f for f in fmts if f in _ALLOWED_FORMATS]
    if not fmts:
        fmts = ["md", "pdf"]

    # Save upload
    job_id = str(uuid.uuid4())
    job_dir = settings.upload_dir / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    file_path = job_dir / file.filename
    file_path.write_bytes(contents)

    # Register job
    create_job(job_id, file.filename, output_formats=fmts)
    logger.info(f"Job {job_id} created — {file.filename} ({len(contents)} bytes) formats={fmts}")

    # Launch background pipeline (import here to avoid circular imports at module load)
    from services.orchestrator import process_job

    background_tasks.add_task(process_job, job_id, file_path)

    return JSONResponse(
        content={"job_id": job_id, "status": "pending", "filename": file.filename, "output_formats": fmts},
        status_code=202,
    )
