"""Markdown → DOCX generator using python-docx.

Parses the OCR Markdown output and produces a Word document with
Noto Sans Thai set as the default font on every run, so that
LibreOffice headless can embed the correct Thai glyphs in the PDF.
"""

import re
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from core.logger import get_logger

logger = get_logger(__name__)

NOTO_THAI = "Noto Sans Thai"


# ── Font helpers ──────────────────────────────────────────────────────────────

def _set_run_font(run, font_name: str = NOTO_THAI) -> None:
    """Force a specific font on a run including the CJK/complex-script slots."""
    run.font.name = font_name
    rpr = run._r.get_or_add_rPr()
    rFonts = rpr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)
    rFonts.set(qn("w:cs"), font_name)


def _set_style_font(style, font_name: str = NOTO_THAI) -> None:
    """Set the font on a paragraph style (Normal/Heading)."""
    style.font.name = font_name
    try:
        rpr = style.element.get_or_add_rPr()
        rFonts = rpr.get_or_add_rFonts()
        rFonts.set(qn("w:ascii"), font_name)
        rFonts.set(qn("w:hAnsi"), font_name)
        rFonts.set(qn("w:eastAsia"), font_name)
        rFonts.set(qn("w:cs"), font_name)
    except Exception:
        pass


# ── Inline Markdown parser ────────────────────────────────────────────────────

def _parse_inline(text: str) -> list[tuple[str, bool, bool]]:
    """Return list of (text, bold, italic) tuples from a Markdown inline string."""
    parts: list[tuple[str, bool, bool]] = []
    pos = 0
    for m in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`", text):
        before = text[pos : m.start()]
        if before:
            parts.append((before, False, False))
        raw = m.group(0)
        if raw.startswith("**"):
            parts.append((m.group(1), True, False))
        elif raw.startswith("*"):
            parts.append((m.group(2), False, True))
        else:  # backtick code
            parts.append((m.group(3), False, False))
        pos = m.end()
    remaining = text[pos:]
    if remaining:
        parts.append((remaining, False, False))
    return parts or [(text, False, False)]


# ── HTML table helper ─────────────────────────────────────────────────────────

def _add_html_table(doc: Document, html: str) -> None:
    """Parse an HTML <table> block and insert it as a Word table."""
    soup = BeautifulSoup(html, "html.parser")
    table_tag = soup.find("table")
    if not table_tag:
        return
    rows = table_tag.find_all("tr")
    if not rows:
        return

    n_cols = max(len(r.find_all(["td", "th"])) for r in rows)
    if n_cols == 0:
        return

    table = doc.add_table(rows=len(rows), cols=n_cols)
    try:
        table.style = "Table Grid"
    except Exception:
        pass

    for r_i, row in enumerate(rows):
        cells = row.find_all(["td", "th"])
        for c_i in range(n_cols):
            cell_tag = cells[c_i] if c_i < len(cells) else None
            text = cell_tag.get_text(separator=" ").strip() if cell_tag else ""
            is_header = (cell_tag is not None and cell_tag.name == "th") or r_i == 0
            word_cell = table.cell(r_i, c_i)
            word_cell.text = ""
            para = word_cell.paragraphs[0]
            run = para.add_run(text)
            _set_run_font(run)
            run.bold = is_header

    doc.add_paragraph()


# ── Main converter ────────────────────────────────────────────────────────────

def markdown_to_docx(md_path: Path, docx_path: Path) -> None:
    """Convert a Markdown file to a DOCX file with Noto Sans Thai as default font."""
    doc = Document()
    md_dir = md_path.parent   # used to resolve relative image paths

    # Apply Noto Sans Thai to all built-in styles
    for style_name in ("Normal", "Heading 1", "Heading 2", "Heading 3",
                       "Heading 4", "Heading 5", "Heading 6"):
        try:
            _set_style_font(doc.styles[style_name])
        except KeyError:
            pass

    md_text = md_path.read_text(encoding="utf-8")
    lines = md_text.split("\n")

    # Skip YAML frontmatter (--- ... ---)
    i = 0
    if lines and lines[0].strip() == "---":
        i = 1
        while i < len(lines) and lines[i].strip() != "---":
            i += 1
        i += 1  # skip closing ---

    html_buffer: list[str] = []
    in_html_table = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # ── Collect multi-line HTML table ──────────────────────────────────────
        if re.match(r"<table", stripped, re.IGNORECASE):
            in_html_table = True
            html_buffer = [line]
            if re.search(r"</table>", stripped, re.IGNORECASE):
                # table opens and closes on the same line
                in_html_table = False
                _add_html_table(doc, "\n".join(html_buffer))
                html_buffer = []
            i += 1
            continue

        if in_html_table:
            if re.match(r"^#{1,6}\s+", stripped):
                # heading signals a new section — unclosed table is malformed OCR output
                logger.warning("Unclosed <table> in OCR output — discarding buffer and resuming at heading")
                in_html_table = False
                html_buffer = []
                # fall through to heading handler below
            else:
                html_buffer.append(line)
                if re.search(r"</table>", stripped, re.IGNORECASE):
                    in_html_table = False
                    _add_html_table(doc, "\n".join(html_buffer))
                    html_buffer = []
                i += 1
                continue

        # ── Heading ────────────────────────────────────────────────────────────
        h_match = re.match(r"^(#{1,6})\s+(.*)", stripped)
        if h_match:
            level = len(h_match.group(1))
            text = h_match.group(2)
            para = doc.add_heading(text, level=level)
            for run in para.runs:
                _set_run_font(run)
            i += 1
            continue

        # ── Horizontal rule (page separator) ──────────────────────────────────
        if stripped in ("---", "***", "___"):
            doc.add_paragraph("─" * 40)
            i += 1
            continue

        # ── Inline image: ![alt](relative/path.ext) ───────────────────────────
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if img_match:
            alt_text = img_match.group(1)
            rel_path = img_match.group(2)
            abs_img = (md_dir / rel_path).resolve()
            if abs_img.exists():
                try:
                    doc.add_picture(str(abs_img), width=Inches(5.5))
                except Exception as exc:
                    logger.warning(f"Could not embed image {abs_img}: {exc}")
                    p = doc.add_paragraph(f"[รูปภาพ: {alt_text}]")
                    for run in p.runs:
                        _set_run_font(run)
                        run.italic = True
            else:
                logger.warning(f"Image not found: {abs_img}")
                p = doc.add_paragraph(f"[รูปภาพไม่พบ: {alt_text}]")
                for run in p.runs:
                    _set_run_font(run)
                    run.italic = True
            i += 1
            continue

        # ── <figure> block — contains Thai description; skip to </figure> ──────
        if re.match(r"<figure>", stripped, re.IGNORECASE):
            figure_lines = [stripped]
            if not re.search(r"</figure>", stripped, re.IGNORECASE):
                i += 1
                while i < len(lines):
                    figure_lines.append(lines[i].strip())
                    if re.search(r"</figure>", lines[i], re.IGNORECASE):
                        i += 1
                        break
                    i += 1
            else:
                i += 1
            # Write the text description as a small italic caption (no image tag)
            # This covers vector-only figures where no raster image was extracted.
            inner = re.sub(r"</?figure>", "", "\n".join(figure_lines), flags=re.IGNORECASE).strip()
            if inner:
                p = doc.add_paragraph(inner)
                for run in p.runs:
                    _set_run_font(run)
                    run.italic = True
                    run.font.size = Pt(9)
            continue

        # ── Empty line ─────────────────────────────────────────────────────────
        if not stripped:
            i += 1
            continue

        # ── Regular paragraph ──────────────────────────────────────────────────
        para = doc.add_paragraph()
        for part_text, bold, italic in _parse_inline(stripped):
            run = para.add_run(part_text)
            _set_run_font(run)
            run.bold = bold
            run.italic = italic
        i += 1

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(docx_path))
    logger.info(f"DOCX written: {docx_path}")
