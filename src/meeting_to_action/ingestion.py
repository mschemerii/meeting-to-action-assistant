"""Local transcript readers. No OCR, external services, or content rewriting."""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path


class TranscriptImportError(ValueError):
    """A transcript could not be safely read."""


@dataclass(frozen=True)
class ImportedTranscript:
    source_filename: str
    transcript_text: str
    source_type: str


def read_txt_transcript(path: str | Path) -> ImportedTranscript:
    source = Path(path).expanduser()
    if source.suffix.lower() != ".txt":
        raise TranscriptImportError(f"Unsupported transcript format: {source.suffix or '(none)'}")
    if not source.is_file():
        raise TranscriptImportError(f"Transcript file not found: {source}")
    try:
        content = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise TranscriptImportError(f"Could not read UTF-8 transcript '{source.name}': {error}") from error
    if not content.strip():
        raise TranscriptImportError(f"Transcript is empty: {source.name}")
    return ImportedTranscript(source.name, content, "txt")


def read_transcript(path: str | Path) -> ImportedTranscript:
    """Extract readable text from TXT, DOCX or text-based PDF."""
    source = Path(path).expanduser()
    suffix = source.suffix.lower()
    if suffix not in {".txt", ".docx", ".pdf"}:
        raise TranscriptImportError(f"Unsupported transcript format: {suffix or '(none)'}")
    if suffix == ".txt":
        return read_txt_transcript(source)
    if not source.is_file():
        raise TranscriptImportError(f"Transcript file not found: {source}")
    try:
        if suffix == ".docx":
            from docx import Document
            doc = Document(source)
            # Include tables in document order as well as normal paragraphs.
            from docx.oxml.ns import qn
            lines = []
            for block in doc.element.body.iterchildren():
                if block.tag == qn("w:p"):
                    from docx.text.paragraph import Paragraph
                    lines.append(Paragraph(block, doc).text)
                elif block.tag == qn("w:tbl"):
                    from docx.table import Table
                    table = Table(block, doc)
                    for row in table.rows:
                        lines.append(" | ".join(cell.text for cell in row.cells))
            content = "\n".join(lines)
        else:
            from pypdf import PdfReader
            reader = PdfReader(source, strict=True)
            if reader.is_encrypted:
                raise TranscriptImportError("Encrypted PDFs are not supported.")
            content = "\n".join(page.extract_text(extraction_mode="plain") or "" for page in reader.pages)
    except TranscriptImportError:
        raise
    except Exception as error:
        raise TranscriptImportError(f"Malformed or unreadable {suffix.upper()[1:]} document '{source.name}': {error}") from error
    if not content.strip():
        raise TranscriptImportError(
            f"No selectable text in {source.name}; scanned files and OCR are not supported."
        )
    return ImportedTranscript(source.name, content, suffix[1:])
