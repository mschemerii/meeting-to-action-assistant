"""Week 5 Step 1A: text transcript ingestion tests."""

import pytest

from meeting_to_action.ingestion import TranscriptImportError, read_txt_transcript


def test_reads_utf8_and_preserves_transcript(tmp_path):
    source = tmp_path / "meeting.txt"
    content = "Alex: We approved the plan.\n\nSam: I'll send it by Friday.\n"
    source.write_text(content, encoding="utf-8")

    imported = read_txt_transcript(source)

    assert imported.source_filename == "meeting.txt"
    assert imported.transcript_text == content


def test_accepts_uppercase_txt_extension_and_utf8_bom(tmp_path):
    source = tmp_path / "notes.TXT"
    source.write_bytes(b"\xef\xbb\xbf" + "A: Agreed.\n".encode("utf-8"))
    assert read_txt_transcript(source).transcript_text == "A: Agreed.\n"


@pytest.mark.parametrize("content", ["", " \n\t  "])
def test_rejects_empty_or_whitespace_transcript(tmp_path, content):
    source = tmp_path / "empty.txt"
    source.write_text(content, encoding="utf-8")
    with pytest.raises(TranscriptImportError, match="empty"):
        read_txt_transcript(source)


def test_rejects_unsupported_extension(tmp_path):
    source = tmp_path / "meeting.pdf"
    source.write_text("Not a text transcript", encoding="utf-8")
    with pytest.raises(TranscriptImportError, match="Unsupported"):
        read_txt_transcript(source)


def test_rejects_invalid_utf8(tmp_path):
    source = tmp_path / "bad.txt"
    source.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(TranscriptImportError, match="Could not read UTF-8"):
        read_txt_transcript(source)


def test_rejects_missing_file(tmp_path):
    with pytest.raises(TranscriptImportError, match="not found"):
        read_txt_transcript(tmp_path / "missing.txt")
