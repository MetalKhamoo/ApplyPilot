"""Upload validation and text extraction for resume files.

A file is accepted only if ALL of these hold:
  * the extension is .pdf or .docx
  * the size is within the configured limit and non-empty
  * the leading bytes (magic number) match the claimed type
  * the content actually parses as that format (PyMuPDF / python-docx)
  * readable text can be extracted

Nothing here executes or interprets the content beyond reading text.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from pathlib import PurePath

import fitz  # PyMuPDF
from docx import Document

ALLOWED_EXTENSIONS = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
MAX_PDF_PAGES = 15
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # zip-bomb guard
MIN_TEXT_CHARS = 30
MAX_TEXT_CHARS = 200_000


class ResumeValidationError(Exception):
    """Raised when an upload is rejected. `status_code` maps to the HTTP response."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class ValidatedResume:
    kind: str  # "pdf" | "docx"
    mime_type: str
    text: str
    data: bytes


def safe_display_filename(filename: str | None) -> str:
    """Return a harmless display name (basename only, no control chars, bounded length)."""
    name = PurePath((filename or "resume").replace("\\", "/")).name
    name = "".join(ch for ch in name if ch.isprintable())[:200].strip()
    return name or "resume"


def _extract_pdf(data: bytes) -> str:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt / not a PDF
        raise ResumeValidationError("File is not a valid PDF.") from exc
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise ResumeValidationError("Password-protected PDFs are not supported.")
        if doc.page_count < 1:
            raise ResumeValidationError("PDF has no pages.")
        if doc.page_count > MAX_PDF_PAGES:
            raise ResumeValidationError(f"PDF has too many pages (max {MAX_PDF_PAGES}).")
        return "\n".join(page.get_text("text") for page in doc)
    except ResumeValidationError:
        raise
    except Exception as exc:
        raise ResumeValidationError("PDF content could not be read.") from exc
    finally:
        doc.close()


def _extract_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise ResumeValidationError("File is not a valid DOCX document.")
            if sum(info.file_size for info in archive.infolist()) > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ResumeValidationError("DOCX contents are too large.")
    except zipfile.BadZipFile as exc:
        raise ResumeValidationError("File is not a valid DOCX document.") from exc

    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeValidationError("File is not a valid DOCX document.") from exc

    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = []
            for cell in row.cells:
                if cell.text not in cells:
                    cells.append(cell.text)
            lines.append(" | ".join(c for c in cells if c.strip()))
    return "\n".join(lines)


def validate_and_extract(filename: str | None, data: bytes, max_bytes: int) -> ValidatedResume:
    """Validate an uploaded resume and return its extracted text, or raise ResumeValidationError."""
    ext = PurePath((filename or "").replace("\\", "/")).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeValidationError("Only PDF and DOCX files are accepted.", 415)
    if len(data) == 0:
        raise ResumeValidationError("The uploaded file is empty.")
    if len(data) > max_bytes:
        raise ResumeValidationError(
            f"File is too large (max {max_bytes // (1024 * 1024)} MB).", 413
        )

    if ext == ".pdf":
        if b"%PDF-" not in data[:1024]:
            raise ResumeValidationError("File content is not a PDF (extension does not match content).", 415)
        text = _extract_pdf(data)
        kind = "pdf"
    else:
        if not data.startswith(b"PK\x03\x04"):
            raise ResumeValidationError("File content is not a DOCX (extension does not match content).", 415)
        text = _extract_docx(data)
        kind = "docx"

    text = text.replace("\x00", "").strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ResumeValidationError(
            "No readable text found in the file (scanned/image-only resumes are not supported)."
        )
    return ValidatedResume(kind=kind, mime_type=ALLOWED_EXTENSIONS[ext], text=text[:MAX_TEXT_CHARS], data=data)
