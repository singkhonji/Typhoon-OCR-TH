"""Markdown output generator — MarkdownWriter context manager for streaming writes."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from core.logger import get_logger

logger = get_logger(__name__)


class MarkdownWriter:
    """Context manager that writes OCR pages to a .md file one at a time.

    Usage::

        with MarkdownWriter(stem, output_dir, source_filename, model, total_pages) as writer:
            for page_num, content in pages:
                writer.write_page(content, page_num)
        # writer.path → Path to the written file
    """

    def __init__(
        self,
        stem: str,
        output_dir: Path,
        source_filename: str = "",
        model: str = "",
        total_pages: int = 0,
    ) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        self.path = output_dir / f"{stem}.md"
        self._source_filename = source_filename
        self._model = model
        self._total_pages = total_pages
        self._file: Optional[object] = None
        self._pages_written = 0

    def __enter__(self) -> "MarkdownWriter":
        now = datetime.now(timezone.utc).isoformat()
        self._file = open(self.path, "w", encoding="utf-8", buffering=8192)
        self._file.write("---\n")
        self._file.write(f"source: {self._source_filename}\n")
        self._file.write(f"model: {self._model}\n")
        self._file.write(f"generated_at: {now}\n")
        if self._total_pages:
            self._file.write(f"total_pages: {self._total_pages}\n")
        self._file.write("---\n\n")
        return self

    def write_page(self, content: str, page_num: int) -> None:
        """Append one OCR page to the file and flush immediately."""
        if self._file is None:
            raise RuntimeError("MarkdownWriter must be used as a context manager")
        self._file.write(f"## Page {page_num}\n\n")
        self._file.write(content.strip())
        self._file.write("\n\n---\n\n")
        self._file.flush()
        self._pages_written += 1

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
        if exc_type is None:
            logger.info(f"Markdown written: {self.path} ({self._pages_written} page(s))")
        return False   # do not suppress exceptions
