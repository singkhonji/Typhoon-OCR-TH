"""PDF generator — Markdown → DOCX → PDF via LibreOffice headless.

Each job uses an isolated LibreOffice user-profile under /tmp/lo-profile-{job_id}
so that concurrent conversions never conflict with each other.
"""

import subprocess
from pathlib import Path

from core.logger import get_logger
from generators.docx_generator import markdown_to_docx

logger = get_logger(__name__)


def docx_to_pdf(
    docx_path: Path,
    pdf_path: Path,
    job_id: str,
    timeout: int = 300,
) -> Path:
    """Convert a DOCX to PDF using LibreOffice headless.

    Uses an isolated per-job UserInstallation profile to allow concurrent
    conversions without LibreOffice lock-file conflicts.
    """
    profile = f"file:///tmp/lo-profile-{job_id}"
    cmd = [
        "libreoffice",
        f"-env:UserInstallation={profile}",
        "--headless",
        "--convert-to", "pdf",
        "--outdir", str(pdf_path.parent),
        str(docx_path),
    ]

    logger.info(f"[{job_id}] LibreOffice: {docx_path.name} → PDF")
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    if result.returncode != 0:
        logger.error(f"LibreOffice stderr: {result.stderr}")
        raise RuntimeError(
            f"LibreOffice conversion failed (rc={result.returncode}): {result.stderr}"
        )

    # LibreOffice names the output <stem>.pdf in outdir
    lo_output = pdf_path.parent / docx_path.with_suffix(".pdf").name
    if lo_output != pdf_path and lo_output.exists():
        lo_output.rename(pdf_path)

    if not pdf_path.exists():
        raise RuntimeError(f"PDF not found after LibreOffice conversion: {pdf_path}")

    logger.info(f"PDF written: {pdf_path}")
    return pdf_path


def markdown_to_pdf(
    md_path: Path,
    pdf_path: Path,
    job_id: str,
    timeout: int = 300,
) -> Path:
    """Convert a Markdown file to PDF via intermediate DOCX.

    Pipeline: .md → .docx (python-docx) → .pdf (LibreOffice headless)
    The intermediate .docx is cleaned up after conversion.
    """
    docx_path = md_path.with_suffix(".docx")
    try:
        markdown_to_docx(md_path, docx_path)
        docx_to_pdf(docx_path, pdf_path, job_id, timeout)
    finally:
        if docx_path.exists():
            docx_path.unlink(missing_ok=True)
    return pdf_path
