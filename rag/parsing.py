"""Structure-aware parsing of the NovaTech policy layout.

Layout (verified against POL-001..003):
  * every page starts with a marker line ending in "POL-00N | <page>",
    followed by a running title, a page subtitle and a "POL-00N | Version ..." line;
  * sections start with "N. Title" (top level) or "N.N Title", optionally tagged "(BR-nnn)".
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from .models import ParsedDocument, Section

PAGE_MARKER = re.compile(r"\b(POL-\d{3})\s*\|\s*(\d{1,3})\s*$")
META_LINE = re.compile(
    r"^(POL-\d{3})\s*\|\s*Version\s+([\d.]+)(?:\s*\(([^)]*)\))?"
    r"\s*\|\s*Effective date:\s*(.+?)\s*\|\s*Owner:\s*(.+?)\s*$"
)
# "5.1 Title" or "1. Title"; one or two digits so a wrapped "2026. The ..." is not a heading.
HEADING = re.compile(r"^(\d{1,2}\.\d{1,2}|\d{1,2}\.)\s+(\S.*)$")
FILE_ID = re.compile(r"(POL-\d{3})")
BR_RANGE = re.compile(r"BR-(\d{3})\s*(?:to|through|-|–)\s*BR-(\d{3})")
BR_ID = re.compile(r"BR-(\d{3})")


class ParseError(ValueError):
    """The document does not follow the expected policy structure."""


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return text.replace("­", "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")


def extract_rule_ids(text: str) -> Tuple[str, ...]:
    """BR-nnn ids in a heading; 'BR-014 to BR-017' expands to the whole range."""
    ids = set()
    for a, b in BR_RANGE.findall(text):
        lo, hi = int(a), int(b)
        if 0 <= hi - lo <= 20:
            ids.update(f"BR-{n:03d}" for n in range(lo, hi + 1))
    ids.update(f"BR-{n}" for n in BR_ID.findall(text))
    return tuple(sorted(ids))


def _join_lines(lines: Sequence[str]) -> str:
    out = ""
    for ln in lines:
        if not out:
            out = ln
        elif re.search(r"\w-$", out) and ln[:1].islower():
            out += ln          # "part-" + "time" -> "part-time"
        else:
            out += " " + ln
    return re.sub(r"\s+", " ", out).strip()


def _key(section_id: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in section_id.split("."))


def _title_from_filename(file_name: str) -> str:
    stem = Path(file_name).stem
    stem = re.sub(r"^POL-\d{3}[_\-\s]*", "", stem)
    return stem.replace("_", " ").strip() or Path(file_name).stem


def _page_header(lines: Sequence[str]) -> Optional[Tuple[int, int, Optional[str]]]:
    """Find the running header at the top of a page.

    The header is everything from the first non-empty line through the "POL-00N | Version ..."
    line, and must contain a page marker. This holds whether a PDF extractor emits
    "NOVATECH ... POL-001 | 1" as one line or as two (left text, then the right-aligned marker).
    Returns (index of meta line, index of marker line, running title) or None.
    """
    nonempty = [k for k, ln in enumerate(lines) if ln][:6]
    meta_k = next((k for k in nonempty if META_LINE.match(lines[k])), None)
    if meta_k is None:
        return None
    head = [k for k in nonempty if k <= meta_k]
    marker_k = next(
        (k for k in head if PAGE_MARKER.search(lines[k]) and not META_LINE.match(lines[k])), None
    )
    if marker_k is None:
        return None
    title = lines[head[-3]] if len(head) >= 3 and head[-3] != marker_k else None
    return meta_k, marker_k, title


def parse_policy(pages: Sequence[str], file_name: str, source_path: str = "") -> ParsedDocument:
    warnings: List[str] = []
    marker_id: Optional[str] = None
    title: Optional[str] = None
    meta: Optional[Tuple[str, ...]] = None
    raw_sections: List[dict] = []
    cur: Optional[dict] = None
    last_key: Optional[Tuple[int, ...]] = None
    preamble_lines = 0

    for p_idx, page in enumerate(pages, start=1):
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in normalize_text(page).split("\n")]
        page_no = p_idx
        i, n = 0, len(lines)

        top = _page_header(lines)
        if top is not None:
            meta_k, marker_k, page_title = top
            marker = PAGE_MARKER.search(lines[marker_k])
            if marker_id is None:
                marker_id = marker.group(1)
            elif marker.group(1) != marker_id:
                warnings.append(f"page {p_idx}: marker for {marker.group(1)} inside {marker_id}")
            page_no = int(marker.group(2))
            if title is None and page_title:
                title = page_title
            if meta is None:
                meta = META_LINE.match(lines[meta_k]).groups()  # type: ignore[union-attr]
            i = meta_k + 1

        while i < n:
            ln = lines[i]
            if not ln:
                i += 1
                continue

            marker = PAGE_MARKER.search(ln)
            if marker and not META_LINE.match(ln):
                if marker_id is None:
                    marker_id = marker.group(1)
                elif marker.group(1) != marker_id:
                    warnings.append(f"page {p_idx}: marker for {marker.group(1)} inside {marker_id}")
                page_no = int(marker.group(2))
                # header block = next three non-empty lines: running title, subtitle, meta line
                block: List[Tuple[int, str]] = []
                j = i + 1
                while j < n and len(block) < 3:
                    if lines[j]:
                        block.append((j, lines[j]))
                    j += 1
                meta_pos = next((k for k, (_, t) in enumerate(block) if META_LINE.match(t)), None)
                if meta_pos is None:
                    warnings.append(f"page {p_idx}: header block not recognised; left in the text")
                    i += 1
                    continue
                if title is None and meta_pos == 2:
                    title = block[0][1]
                if meta is None:
                    meta = META_LINE.match(block[meta_pos][1]).groups()  # type: ignore[union-attr]
                i = block[meta_pos][0] + 1
                continue

            heading = HEADING.match(ln)
            if heading:
                sid = heading.group(1).rstrip(".")
                key = _key(sid)
                if last_key is None:
                    accepted = key[0] <= 2
                else:
                    accepted = key > last_key and key[0] <= last_key[0] + 2
                if accepted:
                    cur = {"sid": sid, "title": heading.group(2), "page": page_no, "lines": []}
                    raw_sections.append(cur)
                    last_key = key
                    i += 1
                    continue
                warnings.append(
                    f"page {p_idx}: '{ln[:40]}' looks like a heading but breaks the numbering; kept as text"
                )

            if cur is not None:
                cur["lines"].append(ln)
            else:
                preamble_lines += 1
            i += 1

    file_id = FILE_ID.search(file_name)
    file_id_str = file_id.group(1) if file_id else None
    document_id = marker_id or file_id_str
    if document_id is None:
        raise ParseError(f"{file_name}: cannot determine the policy ID (no page marker, no POL-nnn in the name)")
    if marker_id and file_id_str and marker_id != file_id_str:
        warnings.append(f"file name says {file_id_str} but the content says {marker_id}; using {marker_id}")
    if not raw_sections:
        raise ParseError(f"{file_name}: no numbered sections found")
    if preamble_lines:
        warnings.append(f"{preamble_lines} line(s) before the first section were ignored")

    sections = [
        Section(
            section_id=s["sid"],
            title=s["title"],
            page=s["page"],
            body=_join_lines(s["lines"]),
            rule_ids=extract_rule_ids(s["title"]),
        )
        for s in raw_sections
    ]
    empty = [s.section_id for s in sections if not s.body]
    if empty:
        warnings.append(f"sections with no body text: {', '.join(empty)}")

    return ParsedDocument(
        document_id=document_id,
        title=title or _title_from_filename(file_name),
        file_name=file_name,
        source_path=source_path or file_name,
        sections=sections,
        version=meta[1] if meta else None,
        status=meta[2] if meta else None,
        effective_date=meta[3] if meta else None,
        owner=meta[4] if meta else None,
        warnings=warnings,
    )
