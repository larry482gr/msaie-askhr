"""Checks applied to LLM-written workflow wording (app.agent.answers.verify)."""
from app.agent import answers

ALLOWED = {("POL-003", "5.2"), ("POL-003", "4.1")}
SECTIONS = {
    ("POL-003", "5.2"): "Prior approval is mandatory before an international remote work arrangement begins.",
    ("POL-003", "4.1"): "The annual limit is 30 calendar days of international remote work per calendar year.",
}


def check(text, must_state=(30,)):
    return answers.verify(text, must_state, [], ALLOWED, section_text=SECTIONS)


def test_a_well_formed_answer_passes():
    text = ("The annual limit is 30 calendar days [POL-003 §4.1]. Prior approval is mandatory before the arrangement "
            "begins [POL-003 §5.2].")
    assert check(text) == []


def test_internal_status_labels_are_rejected():
    for label in ("eligible_subject_to_approval", "outside_standard_policy", "Your assessment status is fine"):
        assert any("internal label" in p for p in check(f"The limit is 30 days. {label}."))


def test_a_citation_that_shares_nothing_with_its_sentence_is_rejected():
    text = "Employees must submit equipment invoices through the finance portal quickly [POL-003 §5.2]."
    assert any("share nothing" in p for p in check(text))


def test_short_tool_fact_sentences_are_not_judged():
    assert check("The limit is 30 days [POL-003 §5.2].") == []


def test_unknown_section_still_rejected_by_the_existing_check():
    assert any("not retrieved" in p for p in check("The limit is 30 calendar days [POL-003 §9.9]."))


def test_prompt_keeps_the_new_rules():
    p = answers.COMPOSE_SYSTEM
    assert "Add no advice" in p and "carry no citation" in p and "internal labels" in p


def test_numbers_may_be_written_as_words_up_to_99():
    for n, text in ((12, "twelve working days"), (42, "forty-two calendar days"), (42, "Forty two days"), (30, "thirty days"), (3, "three days")):
        assert answers.number_present(text, n), (n, text)
    assert not answers.number_present("twelve days", 13) and not answers.number_present("a hundred days", 100)
    assert not answers.number_present("the 120 days", 12)      # digits must still match whole numbers
