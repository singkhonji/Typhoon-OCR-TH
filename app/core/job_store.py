import sqlite3
import json
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager
from enum import Enum


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


DB_PATH = Path("/app/outputs/jobs.db")


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                filename TEXT NOT NULL,
                total_pages INTEGER DEFAULT 0,
                completed_pages INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                finished_at TEXT,
                error TEXT,
                output_md_path TEXT,
                output_pdf_path TEXT
            )
        """)
        conn.commit()


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def create_job(job_id: str, filename: str) -> dict:
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO jobs (id, status, filename, created_at) VALUES (?, ?, ?, ?)",
            (job_id, JobStatus.PENDING, filename, now),
        )
    return get_job(job_id)


def get_job(job_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_jobs() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def update_job(job_id: str, **kwargs):
    if not kwargs:
        return
    sets = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [job_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE jobs SET {sets} WHERE id = ?", values)


def set_completed(job_id: str, md_path: str, pdf_path: str):
    update_job(
        job_id,
        status=JobStatus.COMPLETED,
        output_md_path=md_path,
        output_pdf_path=pdf_path,
        finished_at=datetime.utcnow().isoformat(),
    )


def set_failed(job_id: str, error: str):
    update_job(
        job_id,
        status=JobStatus.FAILED,
        error=error,
        finished_at=datetime.utcnow().isoformat(),
    )
