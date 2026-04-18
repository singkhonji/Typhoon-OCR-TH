"""Download and preview endpoints for completed jobs."""

import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse

from core.job_store import get_job

router = APIRouter(tags=["download"])


@router.get("/jobs/{job_id}/download")
async def download_file(
    job_id: str,
    fmt: str = Query("md", pattern="^(md|pdf|docx|zip)$"),
):
    """Download the .md, .pdf, .docx, or .zip output for a completed job."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Job not completed yet (status: {job['status']})",
        )

    if fmt == "md":
        path = job.get("output_md_path")
        media_type = "text/markdown"
    elif fmt == "pdf":
        path = job.get("output_pdf_path")
        media_type = "application/pdf"
    elif fmt == "docx":
        path = job.get("output_docx_path")
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:  # zip
        return _build_zip_response(job)

    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail=f"Output .{fmt} file not found")

    return FileResponse(path, media_type=media_type, filename=Path(path).name)


def _build_zip_response(job: dict) -> StreamingResponse:
    """Build a streaming ZIP containing the .md file and images/ directory."""
    md_path = job.get("output_md_path")
    if not md_path or not Path(md_path).exists():
        raise HTTPException(status_code=404, detail="Markdown output not found")

    md_file = Path(md_path)
    output_dir = md_file.parent          # e.g. outputs/{job_id}/
    images_dir = output_dir / "images"
    stem = md_file.stem                  # original filename stem

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Add .md file at root of zip
        zf.write(md_file, arcname=f"{stem}/{md_file.name}")
        # Add all image files if the directory exists
        if images_dir.exists():
            for img in sorted(images_dir.iterdir()):
                if img.is_file():
                    zf.write(img, arcname=f"{stem}/images/{img.name}")

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{stem}.zip"'},
    )


@router.get("/jobs/{job_id}/preview")
async def preview_markdown(job_id: str):
    """Return the raw Markdown text for in-browser rendering."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Job not completed yet (status: {job['status']})",
        )

    path = job.get("output_md_path")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Markdown output not found")

    return PlainTextResponse(Path(path).read_text(encoding="utf-8"))
