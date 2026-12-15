from rag.citations import LABEL_INTERNAL_POLICY, citation_from_result, citations_from_results, display


def _result(chunk_id="POL-003:4.1:1", text="Limit is 30 calendar days."):
    doc, sec, _ = chunk_id.split(":")
    return {
        "document_id": doc, "document_title": "International Work & Tax Policy", "section_id": sec,
        "section_title": "Annual limit (BR-006)", "chunk_id": chunk_id, "page": 2, "text": text, "score": 0.8,
    }


def test_citation_fields():
    c = citation_from_result(_result())
    assert c["source_type"] == "internal_policy" and c["label"] == LABEL_INTERNAL_POLICY
    assert (c["document_id"], c["section_id"], c["chunk_id"], c["page"]) == ("POL-003", "4.1", "POL-003:4.1:1", 2)
    assert c["snippet"] == "Limit is 30 calendar days."


def test_display_form():
    assert display(citation_from_result(_result())) == (
        "POL-003 International Work & Tax Policy, §4.1 Annual limit (BR-006)"
    )


def test_duplicates_are_removed_and_order_kept():
    rs = [_result("POL-003:4.1:1"), _result("POL-002:7.2:1"), _result("POL-003:4.1:1")]
    assert [c["chunk_id"] for c in citations_from_results(rs)] == ["POL-003:4.1:1", "POL-002:7.2:1"]


def test_long_snippets_are_truncated():
    c = citation_from_result(_result(text="word " * 200))
    assert len(c["snippet"]) <= 240 and c["snippet"].endswith("…")
