"""Markdown policy layout (POL-004..006): headings at any level, bold metadata lines, no pages."""
import pytest

from conftest import FIXTURES, FakeSplitter
from rag.ingest import build_chunks, parse_file
from rag.parsing import ParseError, parse_policy

FIXTURE = FIXTURES / "POL-904_Markdown_Layout.md"


@pytest.fixture(scope="module")
def doc():
    return parse_file(FIXTURE)


def test_metadata_and_title_come_from_the_header_lines(doc):
    assert doc.document_id == "POL-904"
    assert doc.title == "Device Security Policy"          # the company prefix is dropped, like the PDF running titles
    assert (doc.version, doc.status, doc.effective_date, doc.owner) == (
        "1.0", "proposed", "1 January 2026", "Human Resources Department")
    assert doc.warnings == []


def test_sections_use_the_printed_numbers_and_containers_are_dropped(doc):
    # "3. Definitions" and "4. Device Security Requirements" only introduce subsections, so they are not citable sections.
    assert [s.section_id for s in doc.sections] == ["1", "2", "3.1", "3.2", "4.1", "4.2", "5"]
    assert all(s.page == 0 for s in doc.sections)          # Markdown has no pages


def test_rule_tags_are_read_from_headings(doc):
    by_id = {s.section_id: s for s in doc.sections}
    assert by_id["4.1"].rule_ids == ("BR-009",) and by_id["4.1"].title == "Mandatory Company-Managed Devices (BR-009)"
    assert by_id["5"].rule_ids == ("BR-014", "BR-015", "BR-016", "BR-017")


def test_markdown_is_reduced_to_plain_text(doc):
    by_id = {s.section_id: s for s in doc.sections}
    assert by_id["1"].body == "This policy sets security requirements for remote work. See the VPN guide for more."
    assert by_id["2"].body == "Applies to all staff, whatever their employment percentage."
    assert by_id["4.1"].body == ("Employees must use company-managed devices when performing remote work. "
                                 "• Manager approval does not remove this requirement. • Personal devices are not allowed.")
    assert by_id["4.2"].body.startswith("Item; Value Annual limit; 30 days")
    for s in doc.sections:
        assert "**" not in s.body and "](" not in s.body and "---" not in s.body


def test_headings_inside_code_fences_are_not_sections(doc):
    assert "9" not in [s.section_id for s in doc.sections]
    assert "Not a heading" in next(s for s in doc.sections if s.section_id == "4.2").body


def test_policy_id_in_the_file_wins_over_the_file_name_with_a_warning():
    text = "# Policy\n\n**Policy ID:** POL-905\n\n## 1. Purpose\n\nText."
    d = parse_policy([text], "POL-904_x.md")
    assert d.document_id == "POL-905" and any("file name says POL-904" in w for w in d.warnings)


def test_id_falls_back_to_the_file_name():
    d = parse_policy(["# Policy\n\n## 1. Purpose\n\nText."], "POL-906_Travel.md")
    assert d.document_id == "POL-906" and d.title == "Policy" and d.version is None


def test_duplicate_section_numbers_are_an_error():
    with pytest.raises(ParseError, match="appears twice"):
        parse_policy(["# P\n\n## 1. A\n\nx\n\n## 1. B\n\ny"], "POL-907_x.md")


def test_out_of_order_and_empty_sections_are_reported_not_hidden():
    d = parse_policy(["# P\n\n## 2. A\n\nx\n\n## 1. B\n\ny\n\n## 3. C\n"], "POL-908_x.md")
    assert any("out of order" in w for w in d.warnings)
    assert any("no body text: 3" in w for w in d.warnings)


def test_unnumbered_heading_inside_a_section_stays_as_text_with_a_warning():
    d = parse_policy(["# P\n\n## 1. A\n\nx\n\n### Note\n\ny"], "POL-909_x.md")
    assert d.sections[0].body == "x Note y" and any("unnumbered heading" in w for w in d.warnings)


def test_no_numbered_headings_is_still_a_parse_error():
    with pytest.raises(ParseError, match="no numbered sections"):
        parse_policy(["# Title\n\njust text\n\n## Appendix\n\nmore"], "POL-910_x.md")


def test_the_plain_numbered_text_layout_still_uses_the_original_parser():
    d = parse_policy(["1. Purpose\nSome text.\n2. Scope\nMore text."], "POL-777_Travel_Rules.md")
    assert d.title == "Travel Rules" and [s.section_id for s in d.sections] == ["1", "2"]


def test_markdown_policy_flows_through_chunking_with_category_and_no_page(make_settings, tmp_path):
    import shutil

    d = tmp_path / "pol"
    d.mkdir()
    shutil.copy(FIXTURE, d / "POL-004_Information_Security.md")   # POL-004 maps to the information_security category
    text = (d / "POL-004_Information_Security.md").read_text().replace("POL-904", "POL-004")
    (d / "POL-004_Information_Security.md").write_text(text)
    chunks, report = build_chunks(make_settings(policy_dir=d), splitter_factory=lambda s, o: FakeSplitter(s, o))
    assert report.ok and {c.document_id for c in chunks} == {"POL-004"}
    assert {c.category for c in chunks} == {"information_security"}
    assert all(c.page == 0 and c.metadata()["page"] == 0 for c in chunks)
    assert "4.1" in {c.section_id for c in chunks}
