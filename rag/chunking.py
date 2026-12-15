"""Chunking (SRS FR-3, SC-6: RecursiveCharacterTextSplitter; deterministic).

Two strategies, so retrieval quality can be compared in the evaluation:

* "section" (default): one chunk per numbered section, so a citation maps 1:1 to a
  section. Sections longer than chunk_size are split with RecursiveCharacterTextSplitter.
  The embedded text is prefixed with the document title and section heading.
* "plain": RecursiveCharacterTextSplitter over the whole document text, ignoring headings
  (the baseline). Each chunk is attributed to the section containing its first character
  and records every section it touches.
"""
from __future__ import annotations

import bisect
from typing import Callable, List, Optional, Tuple

from .models import Chunk, ParsedDocument, Section

SplitterFactory = Callable[[int, int], object]


def default_splitter(chunk_size: int, chunk_overlap: int):
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
    )


def _base(doc: ParsedDocument, category: str, strategy: str, indexed_at: str) -> dict:
    return dict(
        document_id=doc.document_id,
        document_title=doc.title,
        category=category,
        file_name=doc.file_name,
        source_path=doc.source_path,
        version=doc.version or "",
        effective_date=doc.effective_date or "",
        strategy=strategy,
        indexed_at=indexed_at,
    )


def chunk_document(
    doc: ParsedDocument,
    *,
    strategy: str = "section",
    chunk_size: int = 800,
    chunk_overlap: int = 100,
    category: str = "other",
    indexed_at: str = "",
    splitter_factory: Optional[SplitterFactory] = None,
) -> List[Chunk]:
    if strategy == "section":
        return _chunk_by_section(doc, chunk_size, chunk_overlap, category, indexed_at, splitter_factory)
    if strategy == "plain":
        return _chunk_plain(doc, chunk_size, chunk_overlap, category, indexed_at, splitter_factory)
    raise ValueError(f"unknown chunking strategy: {strategy!r}")


def _chunk_by_section(doc, chunk_size, chunk_overlap, category, indexed_at, factory) -> List[Chunk]:
    splitter = None
    out: List[Chunk] = []
    base = _base(doc, category, "section", indexed_at)
    for s in doc.sections:
        if len(s.body) <= chunk_size:
            parts = [s.body]
        else:
            if splitter is None:
                splitter = (factory or default_splitter)(chunk_size, chunk_overlap)
            parts = [p for p in splitter.split_text(s.body) if p.strip()]  # type: ignore[attr-defined]
        for n, part in enumerate(parts, start=1):
            out.append(
                Chunk(
                    chunk_id=f"{doc.document_id}:{s.section_id}:{n}",
                    section_id=s.section_id,
                    section_title=s.title,
                    page=s.page,
                    text=part,
                    rule_ids=s.rule_ids,
                    covered_sections=(s.section_id,),
                    chunk_index=n,
                    embed_text=f"{doc.title} | {s.section_id} {s.title}\n{part}",
                    **base,
                )
            )
    return out


def _chunk_plain(doc, chunk_size, chunk_overlap, category, indexed_at, factory) -> List[Chunk]:
    splitter = (factory or default_splitter)(chunk_size, chunk_overlap)
    blocks: List[str] = []
    spans: List[Tuple[int, int, Section]] = []
    pos = 0
    for s in doc.sections:
        block = f"{s.section_id} {s.title}\n{s.body}"
        spans.append((pos, pos + len(block), s))
        blocks.append(block)
        pos += len(block) + 2  # the "\n\n" separator
    text = "\n\n".join(blocks)
    starts = [sp[0] for sp in spans]

    base = _base(doc, category, "plain", indexed_at)
    counters: dict = {}
    out: List[Chunk] = []
    for d in splitter.create_documents([text]):  # type: ignore[attr-defined]
        content = d.page_content
        start = d.metadata.get("start_index", -1)
        if start is None or start < 0:
            start = max(text.find(content), 0)
        end = start + len(content)
        primary = spans[max(bisect.bisect_right(starts, start) - 1, 0)][2]
        covered = tuple(s.section_id for (a, b, s) in spans if a < end and b > start)
        n = counters.get(primary.section_id, 0) + 1
        counters[primary.section_id] = n
        out.append(
            Chunk(
                chunk_id=f"{doc.document_id}:{primary.section_id}:{n}",
                section_id=primary.section_id,
                section_title=primary.title,
                page=primary.page,
                text=content,
                rule_ids=primary.rule_ids,
                covered_sections=covered or (primary.section_id,),
                chunk_index=n,
                embed_text=content,
                **base,
            )
        )
    return out
