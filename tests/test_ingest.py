import shutil

import pytest

from rag.ingest import IngestError, build_chunks, build_index, discover
from rag.store import InMemoryStore


@pytest.fixture
def policy_dir(tmp_path, sample_path):
    d = tmp_path / "policies"
    d.mkdir()
    shutil.copy(sample_path, d / "POL-900_Sample_Leave.md")
    return d


def test_discover_separates_policies_from_other_files(policy_dir):
    (policy_dir / "README.md").write_text("notes")
    (policy_dir / ".DS_Store").write_text("x")
    files, ignored = discover(policy_dir)
    assert [f.name for f in files] == ["POL-900_Sample_Leave.md"]
    assert ignored == ["README.md"]


def test_missing_directory_is_an_error(tmp_path):
    with pytest.raises(IngestError):
        discover(tmp_path / "nope")


def test_build_index_end_to_end(policy_dir, make_settings, embedder):
    settings = make_settings()
    store = InMemoryStore()
    report = build_index(settings, embedder, store)
    assert report.ok and report.skipped == []
    assert report.documents[0]["document_id"] == "POL-900" and report.documents[0]["sections"] == 9
    assert store.count() == report.chunks_total == 9


def test_rebuilding_replaces_the_index_instead_of_duplicating(policy_dir, make_settings, embedder):
    settings, store = make_settings(), InMemoryStore()
    build_index(settings, embedder, store)
    build_index(settings, embedder, store)
    assert store.count() == 9


def test_corrupt_and_unsupported_files_are_skipped_and_reported(policy_dir, make_settings, embedder):
    (policy_dir / "POL-901_Corrupt.pdf").write_bytes(b"this is not a pdf")
    (policy_dir / "POL-902_Word.docx").write_bytes(b"PK\x03\x04")
    store = InMemoryStore()
    report = build_index(make_settings(), embedder, store)
    assert not report.ok                      # a skipped file must be visible to the caller
    assert {s["file"] for s in report.skipped} == {"POL-901_Corrupt.pdf", "POL-902_Word.docx"}
    assert "unsupported file type" in next(s for s in report.skipped if s["file"].endswith(".docx"))["reason"]
    assert store.count() == 9                 # the good document is still indexed


def test_plain_text_saved_as_pdf_is_skipped_not_indexed_as_garbage(policy_dir, make_settings, embedder, sample_path):
    shutil.copy(sample_path, policy_dir / "POL-903_Text_As_Pdf.pdf")   # the failure mode seen earlier
    report = build_index(make_settings(), embedder, InMemoryStore())
    assert [s["file"] for s in report.skipped] == ["POL-903_Text_As_Pdf.pdf"]


def test_nothing_indexable_fails_loudly_and_keeps_the_old_index(tmp_path, make_settings, embedder, policy_dir):
    settings, store = make_settings(), InMemoryStore()
    build_index(settings, embedder, store)
    (policy_dir / "POL-900_Sample_Leave.md").unlink()
    (policy_dir / "POL-901_Corrupt.pdf").write_bytes(b"junk")
    with pytest.raises(IngestError):
        build_index(settings, embedder, store)
    assert store.count() == 9


def test_duplicate_policy_ids_are_rejected(policy_dir, make_settings, sample_path):
    shutil.copy(sample_path, policy_dir / "POL-900_Copy.md")
    _, report = build_chunks(make_settings())
    assert len(report.documents) == 1
    assert "duplicate policy ID POL-900" in report.skipped[0]["reason"]


def test_category_comes_from_the_policy_id(policy_dir, make_settings):
    shutil.copy(policy_dir / "POL-900_Sample_Leave.md", policy_dir / "POL-001_Paid_Time_Off.md")
    text = (policy_dir / "POL-001_Paid_Time_Off.md").read_text().replace("POL-900", "POL-001")
    (policy_dir / "POL-001_Paid_Time_Off.md").write_text(text)
    chunks, _ = build_chunks(make_settings())
    assert {c.category for c in chunks if c.document_id == "POL-001"} == {"pto"}
    assert {c.category for c in chunks if c.document_id == "POL-900"} == {"other"}
