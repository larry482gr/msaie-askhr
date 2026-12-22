"""Calls MCP tools for one request and records the operational trace (FR-004, UI-4).

A trace entry is {step, tool, parameters, status, latency_ms, output_summary}. The summary is short,
factual and derived from the tool result; it never contains chain-of-thought or credentials (FR-010).
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Protocol


class ToolClient(Protocol):
    async def call(self, name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]: ...


class InProcessTools:
    """Same envelopes as the stdio client, without the subprocess. For tests and local debugging only."""

    def __init__(self, service):
        self._registry = service.registry()

    async def call(self, name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
        fn = self._registry.get(name)
        if fn is None:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": f"Unknown tool {name}."}, "meta": {"tool": name}}
        try:
            return fn(**(arguments or {}))
        except TypeError:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "Invalid tool arguments."}, "meta": {"tool": name}}


def summarise(tool: str, envelope: Dict[str, Any]) -> str:
    if not envelope.get("ok"):
        err = envelope.get("error") or {}
        return f"{err.get('code', 'ERROR')}: {err.get('message', '')}"[:240]
    d = envelope.get("data") or {}
    if tool == "lookup_employee_profile":
        base = f"{d.get('employee_id')} {d.get('name')} ({d.get('department')}, {d.get('employment_country')}, {d.get('work_percentage')}%), manager {d.get('manager_name')}"
        b = d.get("benefits")
        if b:
            base += f"; benefits {b.get('year')}: {'eligible' if b.get('benefits_eligible') else 'not eligible'}, wellness CHF {b.get('wellness_allowance_chf')}"
        elif "benefits" in d:
            base += "; no benefits record"
        return base
    if tool == "check_pto_balance":
        return f"{d.get('year')}: {d.get('remaining_days')} of {d.get('annual_entitlement')} working days remaining ({d.get('days_used')} used)"
    if tool == "search_policy_documents":
        hits = d.get("results", [])
        top = ", ".join(f"{h['document_id']} §{h['section_id']} ({h['score']:.2f})" for h in hits[:4])
        return f"{len(hits)} passage(s)" + (f": {top}" if top else "")
    if tool == "check_policy_compliance":
        c = d.get("calculation") or {}
        bits = [str(d.get("status"))]
        if d.get("timing"):
            bits.append(str(d["timing"]))
        if "excess_days" in c:
            bits.append(f"{c['requested_days']} requested + {c['days_used']} used vs limit {c['annual_limit']} -> excess {c['excess_days']}")
        elif "remaining_after" in c:
            bits.append(f"{c['available_days']} available - {c['requested_days']} requested -> {c['remaining_after']} remaining")
        if d.get("missing"):
            bits.append("missing: " + ", ".join(d["missing"]))
        return "; ".join(bits)
    if tool == "draft_hr_email":
        return f"draft '{d.get('subject')}' to {d.get('recipient')}; {d.get('status')}"
    return "ok"


class ToolRunner:
    """One per request: a client plus the trace that goes into the response."""

    def __init__(self, client: ToolClient):
        self._client = client
        self.trace: List[Dict[str, Any]] = []

    async def call(self, tool: str, **arguments: Any) -> Dict[str, Any]:
        args = {k: v for k, v in arguments.items() if v is not None}
        start = time.perf_counter()
        envelope = await self._client.call(tool, args)
        self.trace.append({
            "step": len(self.trace) + 1,
            "tool": tool,
            "parameters": args,
            "status": "ok" if envelope.get("ok") else "error",
            "latency_ms": round((time.perf_counter() - start) * 1000),
            "output_summary": summarise(tool, envelope),
        })
        return envelope
