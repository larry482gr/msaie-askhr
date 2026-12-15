"""Document loading. SRS FR-1 / SC-7: only PDF and Markdown are supported."""
from __future__ import annotations

from pathlib import Path
from typing import List

SUPPORTED_SUFFIXES = (".pdf", ".md")


class DocumentLoadError(Exception):
    """A document could not be read (corrupted, encrypted, scanned, unreadable)."""


class UnsupportedDocumentError(DocumentLoadError):
    """The file type is not supported (SRS: Word, PowerPoint, Excel, HTML are rejected)."""


def load_pages(path: Path) -> List[str]:
    """Return the text of a document as a list of pages.

    PDF -> one string per page. Markdown -> a single "page"; the parser reads either the
    Markdown-heading layout (POL-004..006) or page markers inside the text.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise UnsupportedDocumentError(
            f"{path.name}: unsupported file type {suffix or '(none)'}; supported: PDF, Markdown"
        )
    if not path.is_file():
        raise DocumentLoadError(f"{path.name}: file not found or not accessible")

    if suffix == ".md":
        try:
            return [path.read_text(encoding="utf-8")]
        except (OSError, UnicodeDecodeError) as exc:
            raise DocumentLoadError(f"{path.name}: cannot read Markdown ({exc})") from exc

    from pypdf import PdfReader  # imported outside the try so a missing package is not hidden

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise DocumentLoadError(f"{path.name}: PDF is encrypted")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except DocumentLoadError:
        raise
    except Exception as exc:  # pypdf raises several unrelated error types on corrupt files
        raise DocumentLoadError(f"{path.name}: cannot read PDF ({type(exc).__name__}: {exc})") from exc

    if not any(p.strip() for p in pages):
        raise DocumentLoadError(f"{path.name}: PDF has no extractable text (scanned document?)")
    return pages
