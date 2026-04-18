"""Job status and listing endpoints."""

from fastapi import APIRouter, HTTPException

from core.job_store import get_job, list_jobs

router = APIRouter(tags=["jobs"])


@router.get("/jobs")
async def get_jobs():
    """Return all jobs ordered by creation time (newest first)."""
    return list_jobs()


@router.get("/jobs/{job_id}")
async def get_job_detail(job_id: str):
    """Return full job details."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/jobs/{job_id}/status")
async def get_job_status(job_id: str):
    """Lightweight status response for polling."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job["id"],
        "status": job["status"],
        "filename": job["filename"],
        "total_pages": job["total_pages"],
        "completed_pages": job["completed_pages"],
        "error": job["error"],
        "output_formats": job.get("output_formats") or ["md", "pdf"],
    }
