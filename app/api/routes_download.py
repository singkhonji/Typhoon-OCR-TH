"""Download and preview endpoints for completed jobs."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from core.job_store import get_job

router = APIRouter(tags=["download"])


@router.get("/jobs/{job_id}/download")
async def download_file(
    job_id: str,
    fmt: str = Query("md", pattern="^(md|pdf)$"),
):
    """Download the .md or .pdf output for a completed job."""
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
    else:
        path = job.get("output_pdf_path")
        media_type = "application/pdf"

    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail=f"Output .{fmt} file not found")

    return FileResponse(path, media_type=media_type, filename=Path(path).name)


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
