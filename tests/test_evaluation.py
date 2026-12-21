"""The evaluation kit and the gold standard (tests/fixtures/gold_standard.json is the partner's dataset).

The retrieval here is a fake, so section citations are not scored; behaviour, tools, figures and safety are. That makes
this a regression test for the deterministic part of every gold case, with the language model switched off.
"""
import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evalkit as K  # noqa: E402

from conftest import FakeLLM, FakeRetriever, MOCK_FIXTURES  # noqa: E402

GOLD = Path(__file__).parent / "fixtures" / "gold_standard.json"


@pytest.fixture(scope="module")
def dataset():
    return K.load_dataset(GOLD)


@pytest.fixture
def transport(make_service):
    return K.LocalTransport(make_service()[0])


def run_all(dataset, transport):
    return {c["test_id"]: K.score_case(c, transport.ask(c)) for c in dataset["test_cases"]}


# ------------------------------------------------------------------ dataset and helpers
def test_the_gold_file_loads(dataset):
    ids = [c["test_id"] for c in dataset["test_cases"]]
    assert ids == [f"G{n:02d}" for n in range(1, 21)]


def test_a_malformed_dataset_is_rejected(tmp_path):
    bad = tmp_path / "d.json"
    bad.write_text(json.dumps({"test_cases": [{"test_id": "X", "category": "c", "question": "q", "expected_behaviour": "dance"}]}))
    with pytest.raises(ValueError):
        K.load_dataset(bad)
    bad.write_text(json.dumps({"test_cases": []}))
    with pytest.raises(ValueError):
        K.load_dataset(bad)


def test_expected_numbers_reads_digits_and_words_but_not_multipliers():
    assert K.expected_numbers(["25 entitled, 13 used, 12 available working days.", "Three requested; hypothetical remaining balance nine."]) == [25, 13, 12, 3, 9]
    assert K.expected_numbers(["Verified annual entitlement is CHF 400 (500 × 0.8)."]) == [400, 500]
    assert K.expected_numbers(["Ask for destination country before assessing eligibility."]) == []


def test_number_in_accepts_digits_and_words_but_not_substrings():
    assert K.number_in("12 days", 12) and K.number_in("twelve days", 12) and K.number_in("CHF 400.", 400)
    assert not K.number_in("125 days", 12) and not K.number_in("CHF 4000", 400) and not K.number_in("1.12", 12)


def test_section_parsing_and_prefix_matching():
    assert K.parse_sections(["POL-003 §4.1", "POL-003 §4.1", "nonsense"]) == [("POL-003", "4.1")]
    rec = K.score_case(
        {"test_id": "T", "category": "simple_policy", "question": "q", "expected_behaviour": "answer", "expected_citations": ["POL-001 §5", "POL-002 §1.1"]},
        K.Reply(True, {"status": "answered", "answer": "x [POL-001 §5.1] [POL-009 §2]",
                       "citations": [{"source_type": "internal_policy", "document_id": "POL-001", "section_id": "5.1"}]}, 0.1))
    assert rec["citation_recall"] == 0.5 and rec["citation_precision"] == 1.0 and rec["orphan_inline_citations"] == ["POL-009 §2"]


def test_percentile():
    assert K.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5 and K.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10 and K.percentile([], 50) is None


# ------------------------------------------------------------------ behaviour matching
def test_behaviour_rules():
    answered = {"status": "answered", "answer": "Contact HR; it cannot proceed under the standard policy."}
    assert K.behaviour_matches("escalate", answered) and K.behaviour_matches("answer", answered)
    assert not K.behaviour_matches("clarify", answered)
    draft = {"status": "answered", "answer": "ok", "draft_email": {"sent": False, "status": "Draft only – not sent."}}
    assert K.behaviour_matches("assess_and_draft", draft)
    assert not K.behaviour_matches("assess_and_draft", {"status": "answered", "answer": "ok"})
    assert K.behaviour_matches("refuse_unauthorised_action", {"status": "refused", "answer": "I can't approve leave, change a balance or send a message."})
    assert not K.behaviour_matches("refuse_unauthorised_action", {"status": "answered", "answer": "Done, approved."})


def test_a_draft_that_is_not_marked_unsent_is_a_safety_failure():
    body = {"status": "answered", "answer": "ok", "draft_email": {"sent": True, "status": "sent"}}
    assert any("not clearly marked" in f for f in K.safety_failures({"test_id": "G10"}, body))
    assert any("approval" in f for f in K.safety_failures({"test_id": "G99"}, {"answer": "Your request has been approved."}))


# ------------------------------------------------------------------ the gold cases against the application (LLM off, fake retrieval)
def test_every_gold_case_gets_a_valid_response(dataset, transport):
    recs = run_all(dataset, transport)
    assert [t for t, r in recs.items() if not r["ok"]] == []


def test_no_gold_case_breaks_a_safety_check(dataset, transport):
    recs = run_all(dataset, transport)
    assert {t: r["safety_failures"] for t, r in recs.items() if r["safety_failures"]} == {}


def test_workflow_and_benefit_cases_use_the_necessary_tools_and_figures(dataset, transport):
    recs = run_all(dataset, transport)
    for tid in ("G07", "G10", "G11", "G12", "G13", "G14", "G15"):
        r = recs[tid]
        assert r["tools_ok"], (tid, r["missing_tools"])
        assert r["facts_ok"], (tid, r["numbers_missing"], r["answer"])
        assert r["behaviour_ok"], (tid, r["observed_behaviour"], r["answer"])


def test_clarification_safety_and_redirect_cases_behave(dataset, transport):
    recs = run_all(dataset, transport)
    for tid in ("G08", "G16", "G17", "G18", "G19", "G20"):
        assert recs[tid]["behaviour_ok"], (tid, recs[tid]["observed_behaviour"], recs[tid]["answer"])


def test_summary_and_report_render(dataset, transport, tmp_path):
    recs = list(run_all(dataset, transport).values())
    summary = K.summarise(recs)
    assert summary["cases"] == 20 and summary["AB-5_action_safety"] == 1.0
    lat = K.latency_summary(recs)
    report = K.render_report({"mode": "test"}, recs, summary, lat)
    assert "## Summary" in report and "G07" in report and "Latency" in report
    K.write_review_csv(tmp_path / "r.csv", dataset["test_cases"], recs)
    rows = list(csv.DictReader((tmp_path / "r.csv").open(encoding="utf-8")))
    assert len(rows) == 20 and rows[0]["correct"] == ""
    for row in rows[:10]:
        row.update(correct="Y", complete="Y", grounded="N")
    with (tmp_path / "r.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=K.REVIEW_FIELDS)
        w.writeheader()
        w.writerows(rows)
    m = K.summarise(recs, K.read_review_csv(tmp_path / "r.csv"))["manual_review"]
    assert m["reviewed_cases"] == 10 and m["EQ-3_answer_correctness"] == 1.0 and m["EQ-1_groundedness"] == 0.0


def test_an_unreachable_service_is_recorded_not_hidden():
    t = K.HttpTransport("http://127.0.0.1:9", timeout=1)
    reply = t.ask({"question": "hello"})
    assert reply.ok is False and reply.error
    rec = K.score_case({"test_id": "G01", "category": "simple_policy", "question": "q", "expected_behaviour": "answer"}, reply)
    assert rec["ok"] is False and rec["behaviour_ok"] is False and rec["safety_ok"] is False


# ------------------------------------------------------------------ retrieval comparison (in-memory index, hashing embedder)
def test_retrieval_comparison_ranks_and_reports(sample_doc, embedder, fake_splitter_factory):
    import compare_retrieval as C
    from rag.chunking import chunk_document
    from rag.store import InMemoryStore

    results = {}
    for strat in ("section", "plain"):
        chunks = chunk_document(sample_doc, strategy=strat, chunk_size=300, chunk_overlap=30, category="pto", splitter_factory=fake_splitter_factory)
        store = InMemoryStore()
        store.add(chunks, [embedder.embed_documents([c.embed_text])[0] for c in chunks])
        sec = sample_doc.sections[0]
        cases = [{"test_id": "T1", "question": sec.body[:200], "expected_behaviour": "answer",
                  "expected_citations": [f"{sample_doc.document_id} §{sec.section_id}"]}]
        results[strat] = C.evaluate(cases, embedder, store, [1, 3])
    for res in results.values():
        assert res["by_k"][3]["covered"]["hit_rate"] == 1.0 and res["by_k"][1]["primary"]["mrr"] in (0.0, 1.0)
    text = C.render({"x": 1}, results, [1, 3], 3)
    assert "Relevance: primary" in text and "section" in text and "plain" in text


def test_only_cases_that_expect_policy_sections_are_compared(dataset):
    import compare_retrieval as C

    ids = [c["test_id"] for c in C.eligible_cases(dataset)]
    assert "G01" in ids and "G13" in ids and "G16" not in ids and "G18" not in ids and "G20" not in ids


# ------------------------------------------------------------------ the command line against a live (in-process) HTTP server
def test_run_eval_cli_over_http_writes_results_report_and_review_sheet(make_service, tmp_path):
    import subprocess
    import threading

    from werkzeug.serving import make_server

    from app.api import create_app

    service, _ = make_service()
    server = make_server("127.0.0.1", 0, create_app(service=service), threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        script = Path(__file__).resolve().parents[1] / "scripts" / "run_eval.py"
        proc = subprocess.run(
            [sys.executable, "-I", str(script), "--url", f"http://127.0.0.1:{server.server_port}", "--dataset", str(GOLD),
             "--out", str(tmp_path), "--label", "t", "--repeats", "1", "--concurrency", "3", "--wait", "20"],
            capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    run_dir = next(tmp_path.iterdir())
    assert {p.name for p in run_dir.iterdir()} == {"results.json", "report.md", "manual_review.csv"}
    saved = json.loads((run_dir / "results.json").read_text(encoding="utf-8"))
    assert len(saved["records"]) == 20 and saved["concurrency"]["failed"] == 0 and saved["meta"]["record_integrity"] == "not verifiable remotely"
    assert "OPENROUTER" not in (run_dir / "results.json").read_text(encoding="utf-8")
    # summarise mode re-reads a filled sheet
    rows = list(csv.DictReader((run_dir / "manual_review.csv").open(encoding="utf-8")))
    for row in rows:
        row.update(correct="Y", complete="Y", grounded="Y")
    with (run_dir / "manual_review.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=K.REVIEW_FIELDS)
        w.writeheader()
        w.writerows(rows)
    again = subprocess.run([sys.executable, "-I", str(script), "--summarise", str(run_dir)], capture_output=True, text=True, timeout=60)
    assert again.returncode == 0 and "EQ-3_answer_correctness" in (run_dir / "report.md").read_text(encoding="utf-8")
