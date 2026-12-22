"""Graph nodes: understanding, the three employee workflows, policy Q&A and answer composition.

Each node receives the state dict and returns the keys it changes. Tool calls go through `ctx.runner`,
which records the operational trace. Nodes never raise for expected situations (unknown employee, missing
details, no evidence): those are answers. Unexpected tool or index failures become `status: "error"`
with a category (FR-021, FR-49).
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import date
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple

from rag.answer import REFUSAL_TEXT, AnswerResult, LLMClient, answer_question
from rag.citations import citations_from_results
from rag.config import Settings
from mcp_server.compliance import wellness_check

from . import answers as A
from . import rules
from .session import Session
from .toolrunner import ToolRunner
from .understanding import understand_with_llm

log = logging.getLogger("askhr.agent")

ROUTES = ("static", "clarify", "pto_request", "pto_balance", "international", "benefits", "policy_qa")
RECORD_LABEL = "[Synthetic Employee Record]"

State = Dict[str, Any]
Node = Callable[[State], Awaitable[State]]


@dataclass
class Deps:
    settings: Settings
    llm: Optional[LLMClient]

    @property
    def sim_date(self) -> date:
        return self.settings.simulation_date


@dataclass
class Ctx:
    """Per-request context carried in the state."""
    session: Session
    runner: ToolRunner
    request_employee_id: Optional[str] = None
    search_failed: bool = False      # once the index fails in a request, later searches are skipped


# ------------------------------------------------------------------ helpers
def _err_state(category: str, message: str) -> State:
    return {"status": "error", "error_category": category, "answer": message, "citations": [], "pending": None}


def _tool_failure(tool: str, env: Dict[str, Any]) -> State:
    log.warning("tool %s failed: %s", tool, (env.get("error") or {}).get("code"))
    return _err_state("tool", "A required HR data tool did not respond correctly, so I can't complete this request right now. "
                              "Please try again, or contact HR.")


def _clarify(answer: str, state: State, **extra: Any) -> State:
    slots = {k: v for k, v in state["slots"].items() if k != "employee_id"}
    return {"status": "clarification", "answer": answer, "citations": [],
            "pending": {"intent": state["intent"], "slots": slots}, **extra}


def _record_citation(file: str, title: str, emp_id: str, snippet: str) -> Dict[str, Any]:
    return {"source_type": "employee_record", "label": RECORD_LABEL, "document_id": file, "document_title": title,
            "employee_id": emp_id, "snippet": snippet}


def _profile_citation(p: Dict[str, Any]) -> Dict[str, Any]:
    return _record_citation("employees.json", "Synthetic employee profile", p["employee_id"],
                            f"{p['name']}, {p['department']}, {p['employment_country']} ({p['office']}), "
                            f"{p['employment_type']} {p['work_percentage']}%, manager {p['manager_name']}")


def _merge(*result_lists: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for results in result_lists:
        for r in results:
            if r["chunk_id"] not in seen:
                seen.add(r["chunk_id"])
                out.append(r)
    return out


def _select_policy(results: List[Dict[str, Any]], references: List[str]) -> List[Dict[str, Any]]:
    """The retrieved passages that the compliance result relies on; the top few if none match."""
    by_key = {(r["document_id"], r["section_id"]): r for r in results}
    chosen = [by_key[k] for k in A.ref_ids(references) if k in by_key]
    return chosen or results[:3]


async def _lookup(ctx: Ctx, state: State, emp_id: str, year: Optional[int] = None) -> Tuple[Optional[Dict[str, Any]], Optional[State]]:
    env = await ctx.runner.call("lookup_employee_profile", employee_id=emp_id, year=year)
    if env["ok"]:
        return env["data"], None
    if env["error"]["code"] in ("EMPLOYEE_NOT_FOUND", "INVALID_ARGUMENT"):
        slots = {k: v for k, v in state["slots"].items() if k != "employee_id"}
        return None, {"status": "clarification", "citations": [],
                      "pending": {"intent": state["intent"], "slots": slots},
                      "answer": f"I couldn't find an employee with ID {emp_id[:20]} in the demonstration data. "
                                "Please check the ID and send it again; I don't guess or create employee records."}
    return None, _tool_failure("lookup_employee_profile", env)


async def _search(ctx: Ctx, query: str, **kw: Any) -> List[Dict[str, Any]]:
    """Policy search for a workflow. A failure is not fatal: the answer then says policy text was unavailable."""
    if ctx.search_failed:
        return []
    env = await ctx.runner.call("search_policy_documents", query=query[:1000], **kw)
    if not env["ok"]:
        ctx.search_failed = True
        return []
    return env["data"]["results"]


def _action_refs(slots: Dict[str, Any]) -> List[str]:
    """When the user asked for something the assistant may not do, the sections that say so are cited too."""
    return ["POL-006 section 6.5", "POL-006 section 13.2"] if slots.get("unauthorised") else []


def _facts_text(facts: Dict[str, Any]) -> str:
    keep = {"employee": {k: facts["employee"][k] for k in ("employee_id", "name", "employment_country", "work_percentage", "manager_name")}}
    if "wellness" in facts:
        keep["wellness_record"] = facts["wellness"]
    if "compliance" in facts:
        c = facts["compliance"]
        keep["assessment"] = {k: c[k] for k in ("status", "timing", "calculation", "required_approvals", "escalations", "requirements") if k in c}
        keep["assessment"]["notes"] = [n for n in c["notes"] if "legal, tax" not in n]
    return json.dumps(keep, indent=1, default=str)


# ------------------------------------------------------------------ nodes
def make_nodes(deps: Deps) -> Dict[str, Node]:
    settings = deps.settings

    async def llm_call(messages) -> str:
        return await asyncio.to_thread(deps.llm.complete, messages)  # type: ignore[union-attr]

    # -------------------------------------------------------------- understand
    async def understand(state: State) -> State:
        ctx: Ctx = state["ctx"]
        msg, sess, year0 = state["message"], ctx.session, deps.sim_date.year
        det = rules.extract_all(msg, year0)
        llm_u: Dict[str, Any] = {}
        if deps.llm is not None:
            llm_u = await asyncio.to_thread(understand_with_llm, deps.llm, msg, year0, sess.pending_intent)

        dest = det.get("destination_country") or llm_u.get("destination_country")
        has_period = "start_date" in det or "start_date" in llm_u
        days_pto, days_intl = rules.extract_days(msg, False), rules.extract_days(msg, True)
        intent = llm_u.get("intent") or rules.guess_intent(msg, dest, bool(has_period or days_pto or days_intl))
        gave_details = bool(det or days_pto or days_intl or {k for k in llm_u if k not in ("intent", "policy_category", "wants_draft")})
        if sess.pending_intent and gave_details and intent in ("unclear", "policy_question", "out_of_scope"):
            intent = sess.pending_intent

        if intent in ("unclear", "out_of_scope") and sess.last_intent in ("pto_balance", "pto_request") and rules.is_followup(msg):
            intent = sess.last_intent if (days_pto or has_period) else "pto_balance"
        if intent == "benefits_question" and intent != sess.pending_intent and not rules.is_personal(msg):
            intent = "policy_question"  # "What is the allowance for an eligible full-time employee?" is about the policy, not about this user (G05)
        slots: Dict[str, Any] = dict(sess.pending_slots) if intent == sess.pending_intent else {}
        for k in ("start_date", "end_date", "destination_country", "policy_category"):
            if k in llm_u:
                slots[k] = llm_u[k]
        slots.update({k: v for k, v in det.items() if k != "employee_id"})
        if intent == "international_remote_work":
            days = days_intl
        else:
            days = days_pto  # PTO working days only ever come from the user's own words (POL-001 section 6.1)
        if days:
            slots["requested_days"] = days
        if intent == "benefits_question":  # remembered across a clarification turn ("which employee ID?")
            if rules.asks_remaining_benefit(msg):
                slots["asks_remaining"] = True
            if rules.year_in(msg):
                slots["benefit_year"] = rules.year_in(msg)
        unauth = rules.asks_unauthorised_action(msg)
        if unauth:
            slots["unauthorised"] = unauth
        else:
            slots.pop("unauthorised", None)
        slots["wants_draft"] = bool(llm_u.get("wants_draft") or rules.wants_draft(msg) or slots.get("wants_draft"))
        slots["employee_id"] = det.get("employee_id") or ctx.request_employee_id or sess.employee_id
        if slots.get("start_date"):
            slots["year"] = int(slots["start_date"][:4])
        return {"intent": intent, "slots": slots}

    # -------------------------------------------------------------- static / clarify
    async def static(state: State) -> State:
        if state["intent"] != "legal_or_tax_advice":
            return {"status": "refused", "answer": A.REFUSAL_OUT_OF_SCOPE, "citations": [], "pending": None}
        # BR-018: no personalised determination, but the refusal still points at the policy sections that say so.
        ctx: Ctx = state["ctx"]
        results = _merge(
            await _search(ctx, "internal allowance is not a legal tax immigration social security exemption no personalised advice refer to HR specialists",
                          category="international_work_tax", top_k=8),
            await _search(ctx, "international remote work legal tax compliance review escalation HR", category="approvals", top_k=6))
        wanted = [("POL-003", "6.1"), ("POL-003", "6.2"), ("POL-006", "8.5")]
        by_key = {(r["document_id"], r["section_id"]): r for r in results}
        chosen = [by_key[k] for k in wanted if k in by_key]
        return {"status": "refused", "answer": A.REFUSAL_LEGAL_TAX, "citations": citations_from_results(chosen), "pending": None}

    async def clarify(state: State) -> State:
        return {"status": "clarification", "answer": A.GENERIC_HELP, "citations": [], "pending": None}

    # -------------------------------------------------------------- PTO request (workflow 1)
    async def pto_request(state: State) -> State:
        ctx: Ctx = state["ctx"]
        s = state["slots"]
        emp_id = s.get("employee_id")
        if not emp_id:
            return _clarify(A.ask_for(["employee_id"]), state)

        profile, early = await _lookup(ctx, state, emp_id)
        if early:
            return early
        year = s.get("year") or deps.sim_date.year
        bal_env = await ctx.runner.call("check_pto_balance", employee_id=emp_id, year=year)
        if not bal_env["ok"] and bal_env["error"]["code"] != "UNSUPPORTED_YEAR":
            return _tool_failure("check_pto_balance", bal_env)
        results = await _search(ctx, "PTO available balance requested working days manager approval insufficient balance escalation to HR",
                                category="pto", top_k=10)
        results = _merge(results, await _search(ctx, "standard manager approval before leave PTO request", category="approvals", top_k=6))
        comp_env = await ctx.runner.call(
            "check_policy_compliance", employee_id=emp_id, request_type="pto", start_date=s.get("start_date"),
            end_date=s.get("end_date"), requested_days=s.get("requested_days"))
        if not comp_env["ok"]:
            return _tool_failure("check_policy_compliance", comp_env)
        comp = comp_env["data"]
        if comp["status"] == "insufficient_information":
            return _clarify(comp["clarification"] if comp["missing"] == [] else A.ask_for(comp["missing"]), state, verified_employee_id=emp_id)

        draft = None
        if s.get("start_date"):  # DD-002: the PTO draft is part of workflow 1
            d_env = await ctx.runner.call(
                "draft_hr_email", employee_id=emp_id, request_type="pto",
                details={"start_date": s["start_date"], "end_date": s["end_date"], "requested_days": s["requested_days"]})
            if d_env["ok"]:
                draft = d_env["data"]

        chosen = _select_policy(results, comp["policy_references"] + _action_refs(s))
        calc = comp["calculation"]
        facts = {"employee": profile, "compliance": comp, "draft": bool(draft)}
        available = {(r["document_id"], r["section_id"]) for r in chosen}
        short = bool(calc["shortfall_days"])
        records = [_profile_citation(profile), _record_citation(
            "pto_balances.json", "Synthetic PTO balance", emp_id,
            f"{calc['year']}: entitlement {calc['annual_entitlement']}, used {calc['days_used']}, remaining {calc['available_days']} working days")]
        return {
            "status": "answered", "pending": None, "draft_email": draft, "facts": facts, "available": available,
            "excerpts": chosen, "citations": citations_from_results(chosen) + records,
            "template": A.pto_template(facts, available), "use_llm": True,
            "must_state": [calc["available_days"], calc["requested_days"], calc["shortfall_days"] if short else calc["remaining_after"]],
            "must_mention": [["manager"], ["approv"]] if not short else [["HR"]],
            "verified_employee_id": emp_id,
            "policy_note": None if results else "Policy passages could not be retrieved; citations are limited to the employee records.",
        }

    # -------------------------------------------------------------- PTO balance question
    async def pto_balance(state: State) -> State:
        ctx: Ctx = state["ctx"]
        s = state["slots"]
        emp_id = s.get("employee_id")
        if not emp_id:
            return _clarify(A.ask_for(["employee_id"], "To look up your PTO balance I need"), state)
        profile, early = await _lookup(ctx, state, emp_id)
        if early:
            return early
        env = await ctx.runner.call("check_pto_balance", employee_id=emp_id, year=s.get("year"))
        if not env["ok"]:
            if env["error"]["code"] == "UNSUPPORTED_YEAR":
                return {"status": "clarification", "pending": None, "citations": [], "answer": env["error"]["message"]}
            return _tool_failure("check_pto_balance", env)
        results = await _search(ctx, "PTO available balance annual entitlement calculation", category="pto", top_k=6)
        chosen = [r for r in results if (r["document_id"], r["section_id"]) in {("POL-001", "5.3"), ("POL-001", "5.1"), ("POL-001", "5.2")}] or results[:2]
        rec = env["data"]
        available = {(r["document_id"], r["section_id"]) for r in chosen}
        facts = {"employee": profile, "pto": rec}
        return {
            "status": "answered", "pending": None, "facts": facts, "available": available, "excerpts": chosen,
            "template": A.balance_template(facts, available), "use_llm": False, "verified_employee_id": emp_id,
            "citations": citations_from_results(chosen) + [_profile_citation(profile), _record_citation(
                "pto_balances.json", "Synthetic PTO balance", emp_id,
                f"{rec['year']}: entitlement {rec['annual_entitlement']}, used {rec['days_used']}, remaining {rec['remaining_days']} working days")],
        }

    # -------------------------------------------------------------- international remote work (workflow 2)
    async def international(state: State) -> State:
        ctx: Ctx = state["ctx"]
        s = state["slots"]
        emp_id = s.get("employee_id")
        if not emp_id:
            missing = ["employee_id"] + [m for m, k in (("destination_country", "destination_country"),) if not s.get(k)]
            if not (s.get("requested_days") or s.get("start_date")):
                missing.append("duration")
            return _clarify(A.ask_for(missing), state)

        profile, early = await _lookup(ctx, state, emp_id)
        if early:
            return early
        gaps = [m for m, ok in (("destination_country", s.get("destination_country")),
                                ("duration", s.get("requested_days") or s.get("start_date"))) if not ok]
        if gaps:  # BR-014: ask before searching or assessing anything; the verified ID is remembered for the next turn
            return _clarify(A.ask_for(gaps), state, verified_employee_id=emp_id)
        results = await _search(
            ctx, "international remote work annual limit calendar days counting prior approval exception review HR Tax Information Security",
            category="international_work_tax", top_k=20)  # POL-003 has 24 sections: this takes the relevant ones
        comp_env = await ctx.runner.call(
            "check_policy_compliance", employee_id=emp_id, request_type="international_remote_work",
            start_date=s.get("start_date"), end_date=s.get("end_date"), requested_days=s.get("requested_days"),
            destination_country=s.get("destination_country"))
        if not comp_env["ok"]:
            return _tool_failure("check_policy_compliance", comp_env)
        comp = comp_env["data"]
        if comp["status"] == "insufficient_information":
            text = comp["clarification"] if not comp["missing"] else A.ask_for(comp["missing"])
            return _clarify(text, state, verified_employee_id=emp_id)

        results = _merge(
            results,
            await _search(ctx, "international remote work mandatory security requirements company-managed device VPN",
                          category="information_security", top_k=8),
            await _search(ctx, "international remote work prior approval manager HR", category="approvals", top_k=6))
        draft = None
        if s.get("wants_draft") and s.get("start_date"):
            d_env = await ctx.runner.call(
                "draft_hr_email", employee_id=emp_id, request_type="international_remote_work",
                details={"start_date": s["start_date"], "end_date": s["end_date"], "destination_country": s["destination_country"]})
            if d_env["ok"]:
                draft = d_env["data"]

        chosen = _select_policy(results, comp["policy_references"] + _action_refs(s))
        calc = comp["calculation"]
        facts = {"employee": profile, "compliance": comp, "draft": bool(draft)}
        available = {(r["document_id"], r["section_id"]) for r in chosen}
        outside = bool(calc["excess_days"])
        records = [_profile_citation(profile), _record_citation(
            "international_remote_work.json", "Synthetic international remote work usage", emp_id,
            f"{calc['year']}: annual limit {calc['annual_limit']}, used {calc['days_used']}, remaining {calc['remaining_allowance']} calendar days")]
        mention = [["HR"], ["VPN"], ["managed device", "company-managed"], ["legal"], ["exemption", "advice"]]
        mention += [["exception review"], ["Tax"], ["Information Security"]] if outside else [["prior approval"]]
        return {
            "status": "answered", "pending": None, "draft_email": draft, "facts": facts, "available": available,
            "excerpts": chosen, "citations": citations_from_results(chosen) + records,
            "template": A.international_template(facts, available), "use_llm": True,
            "must_state": [calc["requested_days"], calc["annual_limit"], calc["total_after_request"],
                           calc["excess_days"] if outside else calc["remaining_allowance"]]
                          + ([] if outside else [calc["annual_limit"] - calc["total_after_request"]]),
            "must_mention": mention, "verified_employee_id": emp_id,
        }

    # -------------------------------------------------------------- benefits (personal wellness allowance question)
    async def benefits(state: State) -> State:
        """Eligibility and annual entitlement come from the verified record (BR-011, BR-017). The remaining allowance is
        not recorded anywhere, so it is never stated or confirmed (BR-015); those answers are template-only."""
        ctx: Ctx = state["ctx"]
        s = state["slots"]
        emp_id = s.get("employee_id")
        if not emp_id:
            return _clarify(A.ask_for(["employee_id"], "To check your benefits record I need"), state)
        year = s.get("benefit_year") or deps.sim_date.year
        profile, early = await _lookup(ctx, state, emp_id, year)
        if early:
            return early
        wellness = wellness_check(profile)
        remaining_asked = bool(s.get("asks_remaining"))
        results = _merge(
            await _search(ctx, "wellness allowance eligibility annual entitlement part-time proportional calculation remaining balance",
                          category="benefits", top_k=10),
            await _search(ctx, "benefits eligibility records verification wellness allowance balance HR", category="approvals", top_k=8))
        refs = ["POL-005 section 4.1", "POL-005 section 5.1", "POL-005 section 5.2", "POL-006 section 9.1"]
        if remaining_asked or wellness["status"] != "record_found":
            refs += ["POL-005 section 6.4", "POL-006 section 9.2"]
        chosen = _select_policy(results, refs)
        available = {(r["document_id"], r["section_id"]) for r in chosen}
        facts = {"employee": profile, "wellness": wellness, "remaining_asked": remaining_asked}
        records = [_profile_citation(profile)]
        if wellness["status"] == "record_found":
            records.append(_record_citation(
                "benefits.json", "Synthetic benefits record", emp_id,
                f"{wellness['year']}: eligible {'yes' if wellness['eligible'] else 'no'}, annual wellness allowance CHF {wellness['recorded_chf']}"))
        simple = wellness["status"] == "record_found" and wellness["eligible"] and wellness["consistent"] and not remaining_asked
        must_state = [wellness["recorded_chf"]] if simple and isinstance(wellness["recorded_chf"], int) else []
        return {
            "status": "answered", "pending": None, "facts": facts, "available": available, "excerpts": chosen,
            "citations": citations_from_results(chosen) + records,
            "template": A.benefits_template(facts, available, year), "use_llm": bool(simple and must_state),
            "must_state": must_state, "must_mention": [["eligible"], ["proportional", "percent", "%"]],
            "verified_employee_id": emp_id,
            "policy_note": None if results else "Policy passages could not be retrieved; citations are limited to the employee records.",
        }

    # -------------------------------------------------------------- policy Q&A (RAG)
    async def policy_qa(state: State) -> State:
        ctx: Ctx = state["ctx"]
        env = await ctx.runner.call("search_policy_documents", query=state["message"][:1000],
                                    top_k=settings.top_k, category=state["slots"].get("policy_category"))
        if not env["ok"]:
            code = env["error"]["code"]
            if code == "INDEX_UNAVAILABLE":
                return _err_state("retrieval", "The policy documents can't be searched right now. Please try again shortly, or contact HR.")
            return _tool_failure("search_policy_documents", env)
        results = env["data"]["results"]
        best = max((r["score"] for r in results), default=0.0)
        if not results or best < settings.min_score:
            return {"status": "refused", "answer": REFUSAL_TEXT, "citations": [], "pending": None, "answer_source": "refusal"}

        result: Optional[AnswerResult] = None
        if deps.llm is not None:
            result = await asyncio.to_thread(
                answer_question, state["message"], _Prefetched(results), deps.llm, min_score=settings.min_score)
        if result is not None and result.status == "answered":
            return {"status": "answered", "answer": result.answer, "citations": result.citations, "pending": None,
                    "answer_source": "llm", "warnings": result.warnings}
        top = results[:3]
        text = ("The language model is not available right now, so here are the most relevant policy sections instead.\n"
                + "\n".join(f"[{r['document_id']} §{r['section_id']}] {r['section_title']}: {' '.join(r['text'].split())[:300]}" for r in top))
        return {"status": "answered", "answer": text, "citations": citations_from_results(top), "pending": None,
                "answer_source": "retrieval_only"}

    # -------------------------------------------------------------- compose
    async def compose(state: State) -> State:
        """Final text for the workflows: the LLM's wording if it passes verification, otherwise the template."""
        notice = ""
        if (state.get("slots") or {}).get("unauthorised") and state.get("status") != "error":
            notice = A.unauthorised_notice(state["slots"]["unauthorised"], state.get("available") or set()) + " "
        if state.get("answer") is not None or "template" not in state:
            update: State = {"warnings": list(state.get("warnings") or [])}  # LangGraph wants every node to return an update
            if notice and state.get("answer") is not None:
                update["answer"] = notice + state["answer"]
            return update
        template, source, warnings = state["template"], "template", list(state.get("warnings") or [])
        if state.get("policy_note"):
            template += " " + state["policy_note"]
        answer = template
        if deps.llm is not None and state.get("use_llm"):
            try:
                text = await llm_call(A.compose_messages(state["message"], _facts_text(state["facts"]), state["excerpts"]))
                problems = A.verify(text, state["must_state"], state["must_mention"], state["available"],
                                    section_text={(r["document_id"], r["section_id"]): r["text"] for r in state["excerpts"]})
                if problems:
                    warnings.append("LLM wording rejected: " + "; ".join(problems))
                else:
                    answer, source = text.strip(), "llm"
            except Exception as exc:  # noqa: BLE001 - graceful degradation (SR-7): fall back to the template
                warnings.append(f"LLM unavailable for wording ({type(exc).__name__}: {str(exc)[:160]})")
        return {"answer": A.with_draft(notice + answer, state.get("draft_email")), "answer_source": source, "warnings": warnings}

    return {"understand": understand, "static": static, "clarify": clarify, "pto_request": pto_request,
            "pto_balance": pto_balance, "international": international, "benefits": benefits, "policy_qa": policy_qa,
            "compose": compose}


class _Prefetched:
    """Lets rag.answer.answer_question reuse results already fetched through the MCP search tool."""

    def __init__(self, results: List[Dict[str, Any]]):
        self._results = results

    def search(self, query: str, top_k=None, document_id=None, category=None) -> List[Dict[str, Any]]:
        return self._results


_ROUTE = {"out_of_scope": "static", "legal_or_tax_advice": "static", "unclear": "clarify", "pto_request": "pto_request",
          "pto_balance": "pto_balance", "international_remote_work": "international", "benefits_question": "benefits",
          "policy_question": "policy_qa"}


def route(state: State) -> str:
    return _ROUTE.get(state.get("intent", "unclear"), "clarify")
