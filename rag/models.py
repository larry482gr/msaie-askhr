"""Plain data classes shared across the RAG package."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Mapping, Optional, Tuple


@dataclass(frozen=True)
class Section:
    section_id: str          # as printed in the policy, e.g. "5.1" or "10"
    title: str               # e.g. "Full-time annual entitlement (BR-001)"
    page: int
    body: str
    rule_ids: Tuple[str, ...] = ()   # BR-nnn tags found in the heading


@dataclass
class ParsedDocument:
    document_id: str                 # e.g. "POL-001"
    title: str                       # running title, e.g. "Paid Time Off Policy"
    file_name: str
    source_path: str
    sections: List[Section]
    version: Optional[str] = None
    status: Optional[str] = None
    effective_date: Optional[str] = None
    owner: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str                    # "{document_id}:{section_id}:{n}"
    document_id: str
    document_title: str
    section_id: str
    section_title: str
    page: int
    text: str                        # text shown to callers / the LLM
    category: str = "other"
    rule_ids: Tuple[str, ...] = ()
    covered_sections: Tuple[str, ...] = ()   # sections a chunk touches (plain strategy)
    file_name: str = ""
    source_path: str = ""
    version: str = ""
    effective_date: str = ""
    chunk_index: int = 1
    strategy: str = "section"
    embed_text: str = ""             # text that is embedded (not stored in the index)
    indexed_at: str = ""

    def metadata(self) -> dict:
        """Chroma-safe metadata (str/int only)."""
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "section_id": self.section_id,
            "section_title": self.section_title,
            "page": int(self.page),
            "category": self.category,
            "rule_ids": ",".join(self.rule_ids),
            "covered_sections": ",".join(self.covered_sections),
            "file_name": self.file_name,
            "source_path": self.source_path,
            "version": self.version,
            "effective_date": self.effective_date,
            "chunk_index": int(self.chunk_index),
            "strategy": self.strategy,
            "indexed_at": self.indexed_at,
        }

    @classmethod
    def from_stored(cls, chunk_id: str, text: str, md: Mapping[str, object]) -> "Chunk":
        def split(key: str) -> Tuple[str, ...]:
            raw = str(md.get(key, "") or "")
            return tuple(p for p in raw.split(",") if p)

        return cls(
            chunk_id=chunk_id,
            document_id=str(md.get("document_id", "")),
            document_title=str(md.get("document_title", "")),
            section_id=str(md.get("section_id", "")),
            section_title=str(md.get("section_title", "")),
            page=int(md.get("page", 0) or 0),
            text=text,
            category=str(md.get("category", "other")),
            rule_ids=split("rule_ids"),
            covered_sections=split("covered_sections"),
            file_name=str(md.get("file_name", "")),
            source_path=str(md.get("source_path", "")),
            version=str(md.get("version", "")),
            effective_date=str(md.get("effective_date", "")),
            chunk_index=int(md.get("chunk_index", 1) or 1),
            strategy=str(md.get("strategy", "section")),
            indexed_at=str(md.get("indexed_at", "")),
        )


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float    # cosine similarity, higher is better
