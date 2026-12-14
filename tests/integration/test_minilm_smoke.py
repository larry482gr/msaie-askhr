"""Smoke test with the real embedding model on the real policies.

Run with:  pytest -m integration -s
Needs langchain-huggingface, sentence-transformers and chromadb; the model is downloaded on first run.

This is a sanity check and a calibration aid, not the evaluation. Retrieval ranking does NOT depend on
MIN_SCORE: that setting is only read by rag.answer.answer_question (scripts/ask.py).
With -s every question prints its best score and the rank of the expected section, which is the data
needed to choose MIN_SCORE and to judge whether a miss is a ranking problem or a test-expectation problem.
"""
import pytest

pytest.importorskip("langchain_huggingface")
pytest.importorskip("chromadb")

from rag.config import REPO_ROOT, Settings  # noqa: E402
from rag.embeddings import get_embedder  # noqa: E402
from rag.ingest import build_index  # noqa: E402
from rag.retriever import MAX_TOP_K, Retriever  # noqa: E402
from rag.store import ChromaStore  # noqa: E402

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (REPO_ROOT / "hr_policies").is_dir(), reason="hr_policies/ not present"),
]

TOP_N = 4

# (question, acceptable sections, category filter or None, required rank)
#
# The last case encodes how the agent will actually call retrieval: once the intent is known it filters by
# category (SRS FR-10). Observed unfiltered on 2026-12-14: POL-003 s4.2 is only rank 6 (0.619 vs 0.712 for
# rank 1) because the generic words "remote work" / "calendar days" pull POL-002 and the Definitions
# sections above it. Filtered to international_work_tax it is rank 2.
IN_SCOPE = [
    ("How many days of paid time off does a full-time employee get per year?", {("POL-001", "5.1")}, None, 4),
    ("What happens if I request more PTO than my available balance?", {("POL-001", "6.4")}, None, 4),
    ("Do I have to use a VPN when I work remotely?", {("POL-002", "8.2"), ("POL-003", "6.3")}, None, 4),
    ("How many days per year can I work remotely from another country?", {("POL-003", "4.1"), ("POL-002", "7.2")}, None, 4),
    ("Who has to review a request that exceeds the international allowance?", {("POL-003", "5.3"), ("POL-002", "7.4")}, None, 4),
    ("How are calendar days counted for international remote work?", {("POL-003", "4.2")}, "international_work_tax", 4),
]

OFF_TOPIC = [
    "What is the best pizza topping?",
    "Who won the football match yesterday?",
    "How do I reset my laptop WiFi password?",
]

# HR-related but not covered by any indexed policy yet (POL-005 is pending): a score threshold cannot
# separate this from in-scope questions; the prompt rule "say so and refer to HR" has to handle it.
HR_BUT_UNCOVERED = ["What is the annual wellness allowance?"]


@pytest.fixture(scope="module")
def retriever(tmp_path_factory):
    chroma = tmp_path_factory.mktemp("chroma")
    settings = Settings.from_env(env={"CHROMA_DIR": str(chroma)})
    embedder = get_embedder(settings)
    store = ChromaStore(settings.chroma_dir, settings.collection)
    report = build_index(settings, embedder, store)
    assert report.ok, report.skipped
    return Retriever(embedder, store, default_k=TOP_N)


def _keys(results):
    return [(r["document_id"], r["section_id"]) for r in results]


def _best_rank(results, acceptable):
    """1-based rank of the first acceptable section, or None if it is not in the results."""
    for i, key in enumerate(_keys(results), start=1):
        if key in acceptable:
            return i
    return None


def _fmt(results, n=6):
    return "\n".join(f"    {i}. {r['score']:.3f}  {r['document_id']} §{r['section_id']}  {r['section_title']}"
                     for i, r in enumerate(results[:n], start=1))


@pytest.mark.parametrize("question, acceptable, category, top_n", IN_SCOPE)
def test_relevant_section_is_in_the_top_n(retriever, question, acceptable, category, top_n):
    results = retriever.search(question, top_k=MAX_TOP_K, category=category)
    rank = _best_rank(results, acceptable)
    where = f" [category={category}]" if category else ""
    print(f"\n[best {results[0]['score']:.3f}] expected {sorted(acceptable)} at rank {rank}{where}: {question}")
    assert rank is not None and rank <= top_n, (
        f"expected one of {sorted(acceptable)} in the top {top_n}{where}; it is at rank {rank} "
        f"(of {MAX_TOP_K} retrieved).\n  top results:\n{_fmt(results)}"
    )


def test_min_score_window(retriever):
    """Prints the window MIN_SCORE must sit in: above every off-topic best score, below every in-scope one."""
    in_best = [retriever.search(q, top_k=1)[0]["score"] for q, *_ in IN_SCOPE]
    off_best = [retriever.search(q, top_k=1)[0]["score"] for q in OFF_TOPIC]
    unc_best = [retriever.search(q, top_k=1)[0]["score"] for q in HR_BUT_UNCOVERED]
    lo, hi = max(off_best), min(in_best)
    print(
        f"\nMIN_SCORE window: off-topic best scores {[round(s, 3) for s in off_best]} (max {lo:.3f}) | "
        f"in-scope best scores {[round(s, 3) for s in in_best]} (min {hi:.3f}) | "
        f"HR-but-uncovered {[round(s, 3) for s in unc_best]}\n"
        f"  => choose MIN_SCORE in ({lo:.3f}, {hi:.3f}); the midpoint is {(lo + hi) / 2:.3f}"
    )
    assert lo < hi, "off-topic and in-scope questions overlap in score; a threshold alone cannot separate them"
