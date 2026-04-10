"""Markdown output generator — MarkdownWriter context manager for streaming writes."""

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from core.logger import get_logger

if TYPE_CHECKING:
    from services.image_extractor import ImageRecord

logger = get_logger(__name__)

# Matches a complete <figure>...</figure> block (possibly on multiple lines)
_FIGURE_RE = re.compile(r"<figure>.*?</figure>", re.DOTALL | re.IGNORECASE)


def _inject_images(content: str, page_idx: int, image_manifest: dict) -> str:
    """Prepend an image reference before each <figure> tag on the page.

    Uses the page's ImageRecord list in order — the Nth <figure> on the page
    gets the Nth extracted image.  If there are more figures than images (e.g.
    vector diagrams that couldn't be extracted), the excess figures are left
    as text-only descriptions.

    The inserted syntax is standard CommonMark:
        ![alt text](images/page_NNN_fig_MM.ext)
    """
    records: list = image_manifest.get(page_idx, [])
    if not records:
        return content

    fig_iter = iter(records)
    parts = []
    last_end = 0

    for m in _FIGURE_RE.finditer(content):
        parts.append(content[last_end : m.start()])
        record = next(fig_iter, None)
        if record is not None:
            rel_path = f"images/{record.path.name}"
            alt = f"Figure {page_idx + 1}-{record.index + 1}"
            parts.append(f"![{alt}]({rel_path})\n")
        parts.append(m.group(0))
        last_end = m.end()

    parts.append(content[last_end:])
    return "".join(parts)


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
        image_manifest: Optional[dict] = None,
    ) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        self.path = output_dir / f"{stem}.md"
        self._source_filename = source_filename
        self._model = model
        self._total_pages = total_pages
        self._image_manifest: dict = image_manifest or {}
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
        """Append one OCR page to the file and flush immediately.

        If an image manifest was provided, image references are injected
        before each <figure> tag using the extracted images for that page.
        page_num is 1-indexed; manifest keys are 0-indexed.
        """
        if self._file is None:
            raise RuntimeError("MarkdownWriter must be used as a context manager")
        page_idx = page_num - 1
        enriched = _inject_images(content.strip(), page_idx, self._image_manifest)
        self._file.write(f"## Page {page_num}\n\n")
        self._file.write(enriched)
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
