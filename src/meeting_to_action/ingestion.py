"""Read plain-text meeting transcripts without altering their content."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class TranscriptImportError(ValueError):
    """A transcript cannot be imported as a supported text document."""


@dataclass(frozen=True)
class ImportedTranscript:
    source_filename: str
    transcript_text: str


def read_txt_transcript(path: str | Path) -> ImportedTranscript:
    """Read a UTF-8 TXT file; reject unsupported, empty, or malformed inputs."""
    source = Path(path).expanduser()
    if source.suffix.lower() != ".txt":
        raise TranscriptImportError(f"Unsupported transcript format: {source.suffix or '(none)'}")
    if not source.is_file():
        raise TranscriptImportError(f"Transcript file not found: {source}")
    try:
        text = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise TranscriptImportError(f"Could not read UTF-8 transcript '{source.name}': {error}") from error
    if not text.strip():
        raise TranscriptImportError(f"Transcript is empty: {source.name}")
    return ImportedTranscript(source_filename=source.name, transcript_text=text)
