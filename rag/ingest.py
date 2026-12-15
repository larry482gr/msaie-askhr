"""Index building: discover -> load -> parse -> chunk -> embed -> store.

A file that cannot be loaded or parsed is logged and skipped (SRS FR-1) and reported, so the
caller (scripts/build_index.py) can fail the build instead of silently shipping a partial index.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .chunking import chunk_document
from .config import DEFAULT_CATEGORIES, Settings
from .embeddings import Embedder
from .loaders import DocumentLoadError, load_pages
from .models import Chunk, ParsedDocument
from .parsing import ParseError, parse_policy
from .store import VectorStore

log = logging.getLogger(__name__)

POLICY_FILE = re.compile(r"^POL-\d{3}", re.IGNORECASE)
EMBED_BATCH = 32


class IngestError(RuntimeError):
    """The index cannot be built (nothing indexable, duplicate IDs, store mismatch)."""


@dataclass
class IngestReport:
    strategy: str
    chunk_size: int
    chunk_overlap: int
    embedding_model: str
    collection: str
    documents: List[dict] = field(default_factory=list)
    skipped: List[dict] = field(default_factory=list)
    ignored: List[str] = field(default_factory=list)
    chunks_total: int = 0
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return bool(self.documents) and not self.skipped


def discover(policy_dir: Path) -> Tuple[List[Path], List[str]]:
    """Policy files are those named POL-nnn*; everything else (e.g. a README) is ignored."""
    policy_dir = Path(policy_dir)
    if not policy_dir.is_dir():
        raise IngestError(f"policy directory not found: {policy_dir}")
    files: List[Path] = []
    ignored: List[str] = []
    for p in sorted(policy_dir.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        if POLICY_FILE.match(p.name):
            files.append(p)
        else:
            ignored.append(p.name)
    return files, ignored


def parse_file(path: Path, policy_dir: Optional[Path] = None) -> ParsedDocument:
    pages = load_pages(path)
    try:
        rel = str(path.relative_to(policy_dir.parent)) if policy_dir else path.name
    except ValueError:
        rel = path.name
    return parse_policy(pages, file_name=path.name, source_path=rel)


def build_chunks(
    settings: Settings,
    *,
    splitter_factory: Optional[Callable] = None,
    now: Optional[datetime] = None,
) -> Tuple[List[Chunk], IngestReport]:
    report = IngestReport(
        strategy=settings.chunking_strategy,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        embedding_model=settings.embedding_model,
        collection=settings.collection,
    )
    files, report.ignored = discover(settings.policy_dir)
    indexed_at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")

    chunks: List[Chunk] = []
    seen_docs: Dict[str, str] = {}
    for path in files:
        try:
            doc = parse_file(path, settings.policy_dir)
            if doc.document_id in seen_docs:
                raise ParseError(
                    f"{path.name}: duplicate policy ID {doc.document_id} (already in {seen_docs[doc.document_id]})"
                )
            doc_chunks = chunk_document(
                doc,
                strategy=settings.chunking_strategy,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
                category=DEFAULT_CATEGORIES.get(doc.document_id, "other"),
                indexed_at=indexed_at,
                splitter_factory=splitter_factory,
            )
        except (DocumentLoadError, ParseError) as exc:
            log.warning("skipping %s: %s", path.name, exc)
            report.skipped.append({"file": path.name, "reason": str(exc)})
            continue
        seen_docs[doc.document_id] = path.name
        chunks.extend(doc_chunks)
        report.documents.append(
            {
                "document_id": doc.document_id,
                "title": doc.title,
                "file": path.name,
                "version": doc.version,
                "sections": len(doc.sections),
                "chunks": len(doc_chunks),
                "warnings": doc.warnings,
            }
        )

    ids = [c.chunk_id for c in chunks]
    if len(ids) != len(set(ids)):
        raise IngestError("duplicate chunk IDs produced; refusing to index")
    report.chunks_total = len(chunks)
    return chunks, report


def build_index(
    settings: Settings,
    embedder: Embedder,
    store: VectorStore,
    *,
    splitter_factory: Optional[Callable] = None,
    now: Optional[datetime] = None,
) -> IngestReport:
    t0 = time.perf_counter()
    chunks, report = build_chunks(settings, splitter_factory=splitter_factory, now=now)
    if not chunks:
        raise IngestError(
            "no chunks produced; nothing was indexed"
            + (f" (skipped: {[s['file'] for s in report.skipped]})" if report.skipped else "")
        )

    # embed first, reset afterwards: a failed build never wipes a working index
    texts = [c.embed_text or c.text for c in chunks]
    embeddings: List[List[float]] = []
    for i in range(0, len(texts), EMBED_BATCH):
        embeddings.extend(embedder.embed_documents(texts[i : i + EMBED_BATCH]))
    if len(embeddings) != len(chunks):
        raise IngestError("embedding count does not match chunk count")

    store.reset()
    store.add(chunks, embeddings)
    if store.count() != len(chunks):
        raise IngestError(f"store holds {store.count()} records, expected {len(chunks)}")

    report.seconds = round(time.perf_counter() - t0, 2)
    return report
