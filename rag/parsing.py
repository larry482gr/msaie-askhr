"""Structure-aware parsing of the NovaTech policy layout.

Two layouts are supported.

Markdown policies (POL-004..006): "## 1. Title" / "### 4.1 Title (BR-009)" headings at any level, a "# NovaTech Solutions
- <Title>" first line and "**Policy ID:** POL-004" style metadata lines. Markdown has no pages, so `page` is 0 there.

PDF policies, layout (verified against POL-001..003):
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


# --- Markdown layout -------------------------------------------------------------------------------------
MD_HEADING = re.compile(r"^ {0,3}#{1,6}\s+(\d{1,2}(?:\.\d{1,2})?)\.?\s+(\S.*?)\s*#*\s*$")
MD_ANY_HEADING = re.compile(r"^ {0,3}#{1,6}\s+(\S.*?)\s*#*\s*$")
MD_H1 = re.compile(r"^ {0,3}#\s+(\S.*?)\s*#*\s*$")
MD_META = re.compile(r"^\*\*([^*:]+?):\*\*\s*(\S.*?)\s*$|^\*\*([^*:]+?)\*\*:\s*(\S.*?)\s*$")
MD_FENCE = re.compile(r"^ {0,3}(```|~~~)")
MD_RULE = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")
MD_TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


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
    joined = normalize_text("\n".join(pages))
    if any(MD_HEADING.match(ln) for ln in joined.split("\n")):
        return _parse_markdown(joined, file_name, source_path)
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


# ------------------------------------------------------------------ Markdown policies
def _md_inline(text: str) -> str:
    """Plain text from a Markdown line: emphasis, code ticks and links are reduced to their words."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])[*_](\S(?:.*?\S)?)[*_](?![\w*])", r"\1", text)
    return text.replace("`", "").strip()


def _md_body_line(raw: str) -> Optional[str]:
    """One body line as plain text; None for lines that carry no text (rules, table separators, comments)."""
    ln = raw.strip()
    if not ln or MD_RULE.match(ln) or MD_TABLE_SEPARATOR.match(ln) or (ln.startswith("<!--") and ln.endswith("-->")):
        return None
    ln = re.sub(r"^>\s?", "", ln)
    ln = re.sub(r"^[-*+]\s+", "• ", ln)
    if ln.startswith("|") and ln.endswith("|"):
        ln = "; ".join(c.strip() for c in ln.strip("|").split("|") if c.strip())
    return _md_inline(ln) or None


def _md_clean_title(title: str) -> str:
    return re.sub(r"\s+", " ", _md_inline(title)).strip()


def _parse_markdown(text: str, file_name: str, source_path: str) -> ParsedDocument:
    warnings: List[str] = []
    raw_sections: List[dict] = []
    cur: Optional[dict] = None
    h1: Optional[str] = None
    meta: dict = {}
    stray = 0
    in_fence = False
    last_key: Optional[Tuple[int, ...]] = None

    for ln in text.split("\n"):
        if MD_FENCE.match(ln):
            in_fence = not in_fence
            continue
        heading = None if in_fence else MD_HEADING.match(ln)
        if heading:
            sid = heading.group(1)
            key = _key(sid)
            if any(r["sid"] == sid for r in raw_sections):
                raise ParseError(f"{file_name}: section {sid} appears twice; section numbers must be unique")
            if last_key is not None and key <= last_key:
                warnings.append(f"section {sid} is out of order (after {'.'.join(map(str, last_key))})")
            cur = {"sid": sid, "title": _md_clean_title(heading.group(2)), "lines": []}
            raw_sections.append(cur)
            last_key = key
            continue

        if cur is None:                      # before the first numbered section: title and metadata
            if not in_fence:
                h = MD_H1.match(ln)
                if h and h1 is None:
                    h1 = _md_clean_title(h.group(1))
                    continue
                m = MD_META.match(ln.strip())
                if m:
                    meta[(m.group(1) or m.group(3)).strip().lower()] = _md_inline(m.group(2) or m.group(4))
                    continue
                if MD_ANY_HEADING.match(ln) or not _md_body_line(ln):
                    continue
            stray += 1
            continue

        if not in_fence and MD_ANY_HEADING.match(ln):    # an unnumbered heading inside a section stays as text
            body = _md_inline(MD_ANY_HEADING.match(ln).group(1))  # type: ignore[union-attr]
            warnings.append(f"unnumbered heading '{body[:40]}' kept as text in section {cur['sid']}")
            cur["lines"].append(body)
            continue
        body_line = ln.rstrip() if in_fence else _md_body_line(ln)
        if body_line:
            cur["lines"].append(body_line.strip())

    file_id = FILE_ID.search(file_name)
    file_id_str = file_id.group(1) if file_id else None
    meta_id = FILE_ID.search(meta.get("policy id", ""))
    meta_id_str = meta_id.group(1) if meta_id else None
    document_id = meta_id_str or file_id_str
    if document_id is None:
        raise ParseError(f"{file_name}: cannot determine the policy ID (no 'Policy ID' line, no POL-nnn in the name)")
    if meta_id_str and file_id_str and meta_id_str != file_id_str:
        warnings.append(f"file name says {file_id_str} but the content says {meta_id_str}; using {meta_id_str}")
    if not raw_sections:
        raise ParseError(f"{file_name}: no numbered sections found")
    if stray:
        warnings.append(f"{stray} line(s) before the first section were ignored")

    # A numbered heading with no text of its own that only introduces subsections ("## 4." then "### 4.1") is a
    # container, not a citable section: it is dropped. Any other empty section is kept and reported.
    sections: List[Section] = []
    for k, r in enumerate(raw_sections):
        body = _join_lines(r["lines"])
        nxt = raw_sections[k + 1]["sid"] if k + 1 < len(raw_sections) else ""
        if not body and nxt.startswith(r["sid"] + "."):
            continue
        sections.append(Section(section_id=r["sid"], title=r["title"], page=0, body=body,
                                rule_ids=extract_rule_ids(r["title"])))
    empty = [s.section_id for s in sections if not s.body]
    if empty:
        warnings.append(f"sections with no body text: {', '.join(empty)}")

    title = h1
    if title:
        parts = re.split(r"\s+[–—-]\s+", title, maxsplit=1)
        if len(parts) == 2 and "novatech" in parts[0].lower():
            title = parts[1].strip()
    status = meta.get("status")
    if status:
        status = re.split(r"\s+[–—-]\s+", status, maxsplit=1)[0].strip().lower()
    return ParsedDocument(
        document_id=document_id,
        title=title or _title_from_filename(file_name),
        file_name=file_name,
        source_path=source_path or file_name,
        sections=sections,
        version=meta.get("version"),
        status=status,
        effective_date=meta.get("effective date"),
        owner=meta.get("policy owner") or meta.get("owner"),
        warnings=warnings,
    )
