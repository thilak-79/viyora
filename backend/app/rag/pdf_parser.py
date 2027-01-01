"""Page-aware PDF and HTML document extraction for Module 3.

Uses PyMuPDF (`fitz`) when installed for layout-aware heading, table, and
scanned-page detection, with a `pypdf` fallback for minimal environments.
HTML extraction uses BeautifulSoup4 (with stdlib `html.parser` fallback) and
sets `page=None` per the shared Evidence schema.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from io import BytesIO
from typing import Literal

PARSER_VERSION = "v1.2"
MIN_TEXT_CHARS_PER_PAGE = 30
_NOISE_CLASS_RE = re.compile(
    r"(?:^|[-_\s])(navbar|nav-menu|mega-menu|main-menu|sidebar|site-footer|site-header|breadcrumb|cookie|accessibility|a11y|skip-link|toolbar)(?:$|[-_\s])",
    re.IGNORECASE,
)
_RELATED_CLASS_RE = re.compile(
    r"(?:^|[-_\s])(related-accounts|related-products|related-items|product-carousel)(?:$|[-_\s])",
    re.IGNORECASE,
)
_WIDGET_NOISE_PHRASES = frozenset({
    "bigger text",
    "bigger cursor",
    "readable font",
    "invert colors",
    "brightness",
    "contrast",
    "grayscale",
    "dark / light",
    "highlight links",
    "read page",
    "calculators",
})


class DocumentParseError(RuntimeError):
    """Raised when a PDF or HTML document is corrupted or unreadable."""


@dataclass(frozen=True)
class ParsedPage:
    """Extracted content for a single PDF page or HTML section."""

    page: int | None
    section: str | None
    text: str
    raw_text: str
    tables: list[list[list[str]]] = field(default_factory=list)
    is_scanned: bool = False
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ParsedDocument:
    """Complete extracted representation of a source document."""

    source_id: str
    file_type: Literal["pdf", "html"]
    title: str | None
    pages: list[ParsedPage]
    warnings: list[str] = field(default_factory=list)
    parser_version: str = PARSER_VERSION


def normalize_text(text: str) -> str:
    """Normalize whitespace without altering words, numbers, or legal meaning."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    collapsed: list[str] = []
    blank_run = 0
    for line in lines:
        if not line:
            blank_run += 1
            if blank_run <= 1 and collapsed:
                collapsed.append("")
        else:
            blank_run = 0
            collapsed.append(line)
    return "\n".join(collapsed).strip()


def _format_table_lines(table_rows: list[list[str]]) -> str:
    formatted: list[str] = []
    for row in table_rows:
        cells = [re.sub(r"\s+", " ", (cell or "")).strip() for cell in row]
        if any(cells):
            formatted.append(" | ".join(cells))
    return "\n".join(formatted)


def _detect_heading_from_text(text: str) -> str | None:
    """Heuristic fallback to identify a section heading from leading lines."""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or len(stripped) > 120:
            continue
        if re.match(r"^(\d+(\.\d+)*\.?\s+)?[A-Z][A-Za-z0-9 &/,()-]{2,}$", stripped):
            if stripped.endswith(".") and len(stripped) > 60:
                continue
            return stripped
    return None


def _parse_pdf_pymupdf(source_id: str, data: bytes) -> ParsedDocument:
    import fitz  # PyMuPDF

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentParseError(f"Corrupted or unreadable PDF ({source_id}): {exc}") from exc

    try:
        if doc.page_count == 0:
            raise DocumentParseError(f"PDF has zero pages ({source_id})")

        title = (doc.metadata or {}).get("title") or None
        pages: list[ParsedPage] = []
        doc_warnings: list[str] = []
        last_section: str | None = None

        for idx in range(doc.page_count):
            page_num = idx + 1
            page = doc.load_page(idx)
            raw_text = page.get_text("text") or ""

            # Detect headings via font sizes in text dict
            section: str | None = None
            try:
                text_dict = page.get_text("dict")
                spans: list[tuple[float, str]] = []
                for block in text_dict.get("blocks", []):
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            txt = (span.get("text") or "").strip()
                            if txt:
                                spans.append((float(span.get("size", 0.0)), txt))
                if spans:
                    sizes = [s for s, _ in spans]
                    median_size = sorted(sizes)[len(sizes) // 2]
                    for size, txt in spans:
                        if size >= median_size * 1.15 and 3 <= len(txt) <= 120:
                            section = txt
                            break
            except Exception:
                section = None

            if not section:
                section = _detect_heading_from_text(raw_text) or last_section
            if section:
                last_section = section

            tables: list[list[list[str]]] = []
            try:
                found_tables = page.find_tables()
                for tbl in found_tables.tables:
                    extracted = tbl.extract()
                    if extracted:
                        tables.append([[cell or "" for cell in row] for row in extracted])
            except Exception:
                pass

            table_block = ""
            if tables:
                table_texts = [_format_table_lines(t) for t in tables]
                table_block = "\n".join(t for t in table_texts if t)

            combined_raw = raw_text
            if table_block and table_block not in raw_text:
                combined_raw = f"{raw_text.rstrip()}\n\n{table_block}".strip()

            normalized = normalize_text(combined_raw)
            alnum_count = sum(ch.isalnum() for ch in normalized)
            has_images = bool(page.get_images(full=False))
            is_scanned = has_images and alnum_count < MIN_TEXT_CHARS_PER_PAGE
            page_warnings: list[str] = []
            if is_scanned:
                msg = (
                    f"Page {page_num} of {source_id} appears scanned or textless "
                    f"(alnum={alnum_count}, has_images={has_images}); OCR required."
                )
                page_warnings.append(msg)
                doc_warnings.append(msg)

            pages.append(
                ParsedPage(
                    page=page_num,
                    section=section,
                    text=normalized,
                    raw_text=combined_raw,
                    tables=tables,
                    is_scanned=is_scanned,
                    warnings=page_warnings,
                )
            )

        return ParsedDocument(
            source_id=source_id,
            file_type="pdf",
            title=title,
            pages=pages,
            warnings=doc_warnings,
        )
    finally:
        doc.close()


def _parse_pdf_pypdf(source_id: str, data: bytes) -> ParsedDocument:
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        raise DocumentParseError(f"Corrupted or unreadable PDF ({source_id}): {exc}") from exc

    if len(reader.pages) == 0:
        raise DocumentParseError(f"PDF has zero pages ({source_id})")

    title = getattr(reader.metadata, "title", None) if reader.metadata else None
    pages: list[ParsedPage] = []
    doc_warnings: list[str] = []
    last_section: str | None = None

    for idx, page in enumerate(reader.pages):
        page_num = idx + 1
        try:
            raw_text = page.extract_text() or ""
        except Exception as exc:
            raise DocumentParseError(f"Failed to read page {page_num} of {source_id}: {exc}") from exc

        normalized = normalize_text(raw_text)
        section = _detect_heading_from_text(normalized) or last_section
        if section:
            last_section = section

        alnum_count = sum(ch.isalnum() for ch in normalized)
        try:
            has_images = bool(page.images)
        except Exception:
            has_images = False
        is_scanned = has_images and alnum_count < MIN_TEXT_CHARS_PER_PAGE
        page_warnings: list[str] = []
        if is_scanned:
            msg = f"Page {page_num} of {source_id} appears scanned or textless (alnum={alnum_count}, has_images=True); OCR required."
            page_warnings.append(msg)
            doc_warnings.append(msg)

        pages.append(
            ParsedPage(
                page=page_num,
                section=section,
                text=normalized,
                raw_text=raw_text,
                tables=[],
                is_scanned=is_scanned,
                warnings=page_warnings,
            )
        )

    return ParsedDocument(
        source_id=source_id,
        file_type="pdf",
        title=title,
        pages=pages,
        warnings=doc_warnings,
    )


def parse_pdf_bytes(source_id: str, data: bytes) -> ParsedDocument:
    """Extract page-aware text, headings, and tables from PDF bytes."""
    if not data:
        raise DocumentParseError(f"Empty PDF bytes for {source_id}")
    try:
        import fitz  # noqa: F401
        return _parse_pdf_pymupdf(source_id, data)
    except ImportError:
        return _parse_pdf_pypdf(source_id, data)


class _FallbackHTMLParser(HTMLParser):
    """Minimal stdlib HTML extractor when BeautifulSoup4 is not installed."""

    SKIP_TAGS = {"script", "style", "nav", "header", "footer", "aside", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title: str | None = None
        self._blocks: list[tuple[str | None, str]] = []
        self._current_heading: str | None = None
        self._collecting_heading = False
        self._heading_buf: list[str] = []
        self._text_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if tag == "title":
            self._in_title = True
        elif tag in ("h1", "h2", "h3", "h4"):
            self._flush_text()
            self._collecting_heading = True
            self._heading_buf = []
        elif tag in ("p", "li", "tr", "div", "section"):
            self._text_buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if tag == "title":
            self._in_title = False
        elif tag in ("h1", "h2", "h3", "h4") and self._collecting_heading:
            heading = normalize_text("".join(self._heading_buf))
            if heading:
                self._current_heading = heading
            self._collecting_heading = False
        elif tag in ("p", "li", "tr"):
            self._text_buf.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title and not self.title:
            self.title = data.strip() or None
        elif self._collecting_heading:
            self._heading_buf.append(data)
        else:
            self._text_buf.append(data)

    def _flush_text(self) -> None:
        text = normalize_text("".join(self._text_buf))
        self._text_buf = []
        if text:
            self._blocks.append((self._current_heading, text))

    def blocks(self) -> list[tuple[str | None, str]]:
        self._flush_text()
        return self._blocks


def parse_html_bytes(source_id: str, data: bytes, encoding: str = "utf-8") -> ParsedDocument:
    """Extract clean main content, headings, and tables from official HTML pages.

    Sets `page=None` on all extracted sections to match the shared Evidence contract.
    """
    if not data:
        raise DocumentParseError(f"Empty HTML bytes for {source_id}")

    html = data.decode(encoding, errors="replace")
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        parser = _FallbackHTMLParser()
        parser.feed(html)
        pages = [
            ParsedPage(page=None, section=sec, text=txt, raw_text=txt)
            for sec, txt in parser.blocks()
        ]
        if not pages:
            raise DocumentParseError(f"No readable content extracted from HTML ({source_id})")
        return ParsedDocument(source_id=source_id, file_type="html", title=parser.title, pages=pages)

    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else None

    for tag in soup.find_all(["script", "style", "nav", "header", "footer", "aside", "noscript"]):
        tag.decompose()

    # Strip navigation / accessibility widgets without removing parent main-content containers
    for elem in list(soup.find_all(True)):
        if getattr(elem, "attrs", None) is None:
            continue
        classes = " ".join(elem.get("class") or [])
        elem_id = elem.get("id") or ""
        role = (elem.get("role") or "").lower()
        if "main-content" in classes.lower() or "editor-content" in classes.lower():
            continue
        if _RELATED_CLASS_RE.search(classes) or _RELATED_CLASS_RE.search(elem_id):
            elem.decompose()
            continue
        if role in ("navigation", "banner", "contentinfo") or _NOISE_CLASS_RE.search(classes) or _NOISE_CLASS_RE.search(elem_id):
            # Never drop a container that wraps substantial <p> body content
            if len(elem.find_all("p")) >= 3 and len(elem.get_text(strip=True)) > 400:
                continue
            elem.decompose()

    root = (
        soup.find("main")
        or soup.find("article")
        or soup.find(class_=re.compile(r"\beditor-content\b", re.I))
        or soup.find(class_=re.compile(r"\baccount-detail\b", re.I))
        or soup.find(class_=re.compile(r"\bmain-content\b", re.I))
        or soup.body
        or soup
    )
    sections: list[ParsedPage] = []
    current_section: str | None = title
    current_lines: list[str] = []
    current_tables: list[list[list[str]]] = []

    def flush_section() -> None:
        raw = "\n".join(current_lines).strip()
        norm = normalize_text(raw)
        if norm:
            sections.append(
                ParsedPage(
                    page=None,
                    section=current_section,
                    text=norm,
                    raw_text=raw,
                    tables=list(current_tables),
                )
            )
        current_lines.clear()
        current_tables.clear()

    for elem in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "table"], recursive=True):
        if elem.name in ("h1", "h2", "h3", "h4"):
            flush_section()
            heading = normalize_text(elem.get_text(" ", strip=True))
            if heading:
                current_section = heading
        elif elem.name == "table":
            rows: list[list[str]] = []
            for tr in elem.find_all("tr"):
                cells = [normalize_text(td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
                if any(cells):
                    rows.append(cells)
            if rows:
                current_tables.append(rows)
                current_lines.append(_format_table_lines(rows))
        else:
            if elem.find_parent("table") is not None:
                continue
            txt = normalize_text(elem.get_text(" ", strip=True))
            if txt:
                current_lines.append(txt)

    flush_section()
    if not sections:
        fallback_txt = normalize_text(root.get_text("\n", strip=True))
        if not fallback_txt:
            raise DocumentParseError(f"No readable content extracted from HTML ({source_id})")
        sections.append(ParsedPage(page=None, section=title, text=fallback_txt, raw_text=fallback_txt))

    # Detect noise-only HTML (e.g., only navigation links or accessibility widget labels)
    non_widget_lines: list[str] = []
    for sec in sections:
        for line in sec.text.splitlines():
            low = line.strip().lower()
            if low and low not in _WIDGET_NOISE_PHRASES:
                non_widget_lines.append(line.strip())
    substantive_chars = sum(sum(ch.isalnum() for ch in line) for line in non_widget_lines)
    if substantive_chars < 60:
        raise DocumentParseError(
            f"HTML extraction for {source_id} yielded only navigation/accessibility noise (substantive_chars={substantive_chars})"
        )

    return ParsedDocument(
        source_id=source_id,
        file_type="html",
        title=title,
        pages=sections,
    )
