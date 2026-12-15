"""The real policies in hr_policies/ must parse cleanly: this is the check that PDF text extraction
produces the structure the citations depend on. It needs only pypdf (no model, no network).

If a section listed here is renamed or renumbered in a policy, this test fails: that is intended,
because the evaluation set cites these section IDs (see CONTRACT.md, "freeze section IDs").
"""
from pathlib import Path

import pytest

from rag.config import REPO_ROOT
from rag.ingest import discover, parse_file

POLICY_DIR = REPO_ROOT / "hr_policies"

pytestmark = pytest.mark.skipif(not POLICY_DIR.is_dir(), reason="hr_policies/ not present")

# Sections the two primary workflows and the policy Q&A depend on.
EXPECTED = {
    "POL-001": {"5.1": "BR-001", "5.2": "BR-002", "5.3": None, "6.2": "BR-003", "6.4": "BR-004", "8.1": None},
    "POL-002": {"5.1": "BR-005", "7.2": "BR-006", "7.3": "BR-007", "7.4": "BR-008", "8.1": "BR-009", "8.2": "BR-010"},
    "POL-003": {"4.1": "BR-006", "4.2": None, "4.3": None, "5.2": "BR-007", "5.3": "BR-008", "6.2": None, "6.3": "BR-009"},
    # Markdown policies. Section ids seen in the real index; the workflows cite 004 sections 9.2, 4.1, 5.1 and 006 sections 6.3, 8.3.
    "POL-004": {"4.1": "BR-009", "5.1": "BR-010", "9.2": None},
    "POL-005": {"5.1": None, "5.2": None},
    "POL-006": {"6.3": "BR-003", "8.3": "BR-007"},
}


@pytest.fixture(scope="module")
def docs():
    files, _ = discover(POLICY_DIR)
    return {d.document_id: d for d in (parse_file(f, POLICY_DIR) for f in files)}


def test_all_policy_files_load_and_parse(docs):
    assert set(EXPECTED) <= set(docs), f"found {sorted(docs)}"


@pytest.mark.parametrize("doc_id", sorted(EXPECTED))
def test_expected_sections_and_rule_tags_exist(docs, doc_id):
    sections = {s.section_id: s for s in docs[doc_id].sections}
    for sid, rule in EXPECTED[doc_id].items():
        assert sid in sections, f"{doc_id} section {sid} not found; parsed {sorted(sections)}"
        assert sections[sid].body, f"{doc_id} section {sid} has no body text"
        if rule:
            assert rule in sections[sid].rule_ids, f"{doc_id} {sid} should be tagged {rule}"


@pytest.mark.parametrize("doc_id", sorted(EXPECTED))
def test_no_parser_warnings_and_headers_are_stripped(docs, doc_id):
    doc = docs[doc_id]
    assert doc.warnings == []
    assert doc.version and doc.effective_date and doc.owner
    for s in doc.sections:
        # header lines contain pipes ("POL-001 | Version ..."); policy body text never does
        assert " | " not in s.body, f"{doc_id} {s.section_id}: page header leaked into the body"
        assert "Fictional academic policy" not in s.body


@pytest.mark.parametrize("doc_id", sorted(EXPECTED))
def test_numbering_is_gapless_enough_to_trust(docs, doc_id):
    keys = [tuple(int(x) for x in s.section_id.split(".")) for s in docs[doc_id].sections]
    assert keys == sorted(keys) and len(keys) == len(set(keys))
    assert len(keys) >= 15, "suspiciously few sections: a heading pattern probably stopped matching"


def test_worked_numbers_the_workflows_rely_on_are_in_the_text(docs):
    by = {(d.document_id, s.section_id): s.body for d in docs.values() for s in d.sections}
    assert "25 working days" in by[("POL-001", "5.1")]
    assert "30 calendar days" in by[("POL-003", "4.1")]
    assert "42 calendar days" in by[("POL-003", "7.1")]
