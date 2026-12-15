import pytest

from rag.chunking import chunk_document


def test_section_strategy_gives_one_chunk_per_short_section(sample_doc):
    chunks = chunk_document(sample_doc, strategy="section", chunk_size=800, chunk_overlap=100, category="pto")
    assert [c.chunk_id for c in chunks] == [f"POL-900:{s.section_id}:1" for s in sample_doc.sections]
    assert all(c.category == "pto" and c.strategy == "section" for c in chunks)


def test_section_chunk_text_is_the_body_and_embedding_text_has_the_heading(sample_doc):
    c = next(c for c in chunk_document(sample_doc) if c.section_id == "3.1")
    assert c.text.startswith("Full-time staff receive 25 vacation days")
    assert c.embed_text.startswith("Sample Leave Policy | 3.1 Vacation days (BR-001)\n")
    assert c.rule_ids == ("BR-001",)
    assert (c.page, c.version, c.effective_date) == (1, "2.1", "1 March 2027")


def test_long_section_is_split_and_ids_are_numbered(sample_doc, fake_splitter_factory):
    chunks = chunk_document(
        sample_doc, strategy="section", chunk_size=60, chunk_overlap=10, splitter_factory=fake_splitter_factory
    )
    ids = [c.chunk_id for c in chunks if c.section_id == "3.1"]
    assert len(ids) > 1 and ids == [f"POL-900:3.1:{n}" for n in range(1, len(ids) + 1)]
    assert all(len(c.text) <= 60 for c in chunks)
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_chunking_is_deterministic(sample_doc, fake_splitter_factory):
    kw = dict(strategy="section", chunk_size=60, chunk_overlap=10, splitter_factory=fake_splitter_factory)
    a = [(c.chunk_id, c.text) for c in chunk_document(sample_doc, **kw)]
    b = [(c.chunk_id, c.text) for c in chunk_document(sample_doc, **kw)]
    assert a == b


def test_plain_strategy_attributes_chunks_to_the_section_where_they_start(sample_doc, fake_splitter_factory):
    chunks = chunk_document(
        sample_doc, strategy="plain", chunk_size=120, chunk_overlap=20, splitter_factory=fake_splitter_factory
    )
    assert all(c.strategy == "plain" and c.embed_text == c.text for c in chunks)
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    # every section is the primary section of at least one chunk or is covered by one
    covered = {s for c in chunks for s in c.covered_sections}
    assert covered == {s.section_id for s in sample_doc.sections}
    # a chunk that spans a heading boundary records both sections
    assert any(len(c.covered_sections) > 1 for c in chunks)
    # first chunk starts at the first heading
    assert chunks[0].section_id == "1" and chunks[0].text.startswith("1 Purpose")


def test_unknown_strategy_is_rejected(sample_doc):
    with pytest.raises(ValueError):
        chunk_document(sample_doc, strategy="semantic")


def test_with_the_real_recursive_splitter(sample_doc):
    pytest.importorskip("langchain_text_splitters")
    section = chunk_document(sample_doc, strategy="section", chunk_size=100, chunk_overlap=10)
    plain = chunk_document(sample_doc, strategy="plain", chunk_size=100, chunk_overlap=10)
    assert all(len(c.text) <= 100 for c in section + plain)
    assert {c.section_id for c in plain} <= {s.section_id for s in sample_doc.sections}
