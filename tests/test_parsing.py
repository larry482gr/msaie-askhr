import pytest

from rag.parsing import ParseError, extract_rule_ids, parse_policy


def test_document_metadata(sample_doc):
    assert sample_doc.document_id == "POL-900"
    assert sample_doc.title == "Sample Leave Policy"
    assert sample_doc.version == "2.1"
    assert sample_doc.status == "draft"
    assert sample_doc.effective_date == "1 March 2027"
    assert sample_doc.owner == "Test Department"


def test_section_ids_in_order(sample_doc):
    assert [s.section_id for s in sample_doc.sections] == ["1", "2", "3", "3.1", "3.2", "4", "4.1", "4.2", "5"]


def test_pages_follow_the_page_markers(sample_doc):
    pages = {s.section_id: s.page for s in sample_doc.sections}
    assert pages["3.2"] == 1 and pages["4"] == 2 and pages["5"] == 2


def test_page_headers_do_not_leak_into_bodies(sample_doc):
    for s in sample_doc.sections:
        assert "Sample Leave Policy" not in s.body
        assert "Version 2.1" not in s.body
        assert "Requests and approval" not in s.body
        assert "Synthetic fixture policy" not in s.body


def test_hyphenated_word_split_across_lines_is_rejoined(sample_doc):
    body = {s.section_id: s.body for s in sample_doc.sections}["2"]
    assert body == "Applies to full-time and part-time staff. Contractors are excluded."


def test_wrapped_line_starting_with_a_year_is_not_a_heading(sample_doc):
    body = {s.section_id: s.body for s in sample_doc.sections}["3.2"]
    assert "31 December 2026. The reset" in body


def test_numbered_body_line_that_breaks_numbering_is_kept_as_text(sample_doc):
    body = {s.section_id: s.body for s in sample_doc.sections}["4.1"]
    assert "30. This line starts with a number" in body
    assert any("breaks the numbering" in w for w in sample_doc.warnings)


def test_rule_ids_from_headings(sample_doc):
    rules = {s.section_id: s.rule_ids for s in sample_doc.sections}
    assert rules["3.1"] == ("BR-001",)
    assert rules["4.2"] == ("BR-014", "BR-015", "BR-016", "BR-017")
    assert rules["1"] == ()


def test_extract_rule_ids_variants():
    assert extract_rule_ids("(BR-012, BR-013)") == ("BR-012", "BR-013")
    assert extract_rule_ids("(BR-014 to BR-017)") == ("BR-014", "BR-015", "BR-016", "BR-017")
    assert extract_rule_ids("no rules here") == ()


def test_markerless_markdown_falls_back_to_the_file_name():
    doc = parse_policy(["1. Purpose\nSome text.\n2. Scope\nMore text."], "POL-777_Travel_Rules.md")
    assert doc.document_id == "POL-777"
    assert doc.title == "Travel Rules"
    assert [s.section_id for s in doc.sections] == ["1", "2"]


def test_no_sections_is_a_parse_error():
    with pytest.raises(ParseError):
        parse_policy(["just a paragraph with no numbered headings"], "POL-778_x.md")


def test_unknown_policy_id_is_a_parse_error():
    with pytest.raises(ParseError):
        parse_policy(["1. Purpose\ntext"], "notes.md")


def test_header_whose_left_and_right_text_are_on_separate_lines_does_not_leak():
    """Some PDF extractors emit a left-aligned and a right-aligned header part as two lines."""
    meta = "POL-780 | Version 1.0 (proposed) | Effective date: 1 January 2026 | Owner: HR"
    pages = [
        f"ACME / Fictional academic policy\nPOL-780 | 1\nTravel Policy\nPurpose\n{meta}\n1. Purpose\nFirst body line.\n2. Scope\nScope text.",
        f"ACME / Fictional academic policy\nPOL-780 | 2\nTravel Policy\nMore\n{meta}\n3. Rules\nRule text.",
    ]
    doc = parse_policy(pages, "POL-780_Travel.pdf")
    assert doc.title == "Travel Policy" and doc.version == "1.0"
    assert doc.warnings == []
    assert {s.section_id: s.body for s in doc.sections} == {
        "1": "First body line.", "2": "Scope text.", "3": "Rule text."
    }
    assert {s.section_id: s.page for s in doc.sections} == {"1": 1, "2": 1, "3": 2}


def test_unrecognised_header_block_is_reported_not_swallowed():
    text = "X / Y POL-779 | 1\nOnly one line\n1. Purpose\nBody text."
    doc = parse_policy([text], "POL-779_x.md")
    assert any("header block not recognised" in w for w in doc.warnings)
    assert doc.sections[0].body == "Body text."
