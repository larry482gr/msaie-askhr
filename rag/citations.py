"""Citations (SRS FR-8, SC-20; BR-017). Shape follows CONTRACT.md section 6."""
from __future__ import annotations

from typing import Dict, Iterable, List

LABEL_INTERNAL_POLICY = "[Internal Corporate Policy]"


def citation_from_result(result: Dict, snippet_chars: int = 240) -> Dict:
    text = " ".join(str(result.get("text", "")).split())
    snippet = text if len(text) <= snippet_chars else text[: snippet_chars - 1].rstrip() + "…"
    return {
        "source_type": "internal_policy",
        "label": LABEL_INTERNAL_POLICY,
        "document_id": result["document_id"],
        "document_title": result["document_title"],
        "section_id": result["section_id"],
        "section_title": result["section_title"],
        "chunk_id": result["chunk_id"],
        "page": result["page"],
        "snippet": snippet,
    }


def citations_from_results(results: Iterable[Dict]) -> List[Dict]:
    """One citation per distinct chunk, original order kept (FR-11: duplicates removed)."""
    seen, out = set(), []
    for r in results:
        if r["chunk_id"] in seen:
            continue
        seen.add(r["chunk_id"])
        out.append(citation_from_result(r))
    return out


def display(citation: Dict) -> str:
    """'POL-003 International Work & Tax Policy, §4.1 Annual limit (BR-006)'"""
    return (
        f"{citation['document_id']} {citation['document_title']}, "
        f"§{citation['section_id']} {citation['section_title']}"
    )
