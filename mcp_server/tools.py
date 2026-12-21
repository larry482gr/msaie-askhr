"""The five AskHR tools as plain Python methods returning the result envelope.

Kept separate from the MCP wiring (server.py) so they can be unit-tested without a transport.
"""
from __future__ import annotations

import logging
import threading
from datetime import date
from typing import Any, Callable, Dict, Optional

from rag.config import DEFAULT_CATEGORIES, Settings

from . import compliance, emails
from .data import PTO, DataStore, normalise_employee_id
from .envelope import (
    INDEX_UNAVAILABLE, INVALID_ARGUMENT, UNSUPPORTED_YEAR, ToolError, run_tool,
)

log = logging.getLogger("askhr.mcp")

SEARCH = "search_policy_documents"
PROFILE = "lookup_employee_profile"
PTO_BALANCE = "check_pto_balance"
COMPLIANCE = "check_policy_compliance"
EMAIL = "draft_hr_email"
TOOL_NAMES = (SEARCH, PROFILE, PTO_BALANCE, COMPLIANCE, EMAIL)

_CATEGORIES = set(DEFAULT_CATEGORIES.values())


def _year(value: Any, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or not 2000 <= value <= 2100:
        raise ToolError(INVALID_ARGUMENT, "year must be a four-digit calendar year, for example 2026.")
    return value


class ToolService:
    def __init__(
        self,
        settings: Settings,
        store: Optional[DataStore] = None,
        retriever: Any = None,
        retriever_factory: Optional[Callable[[Settings], Any]] = None,
    ):
        self.settings = settings
        self.store = store or DataStore(settings.mock_data_dir)
        self._retriever = retriever
        self._retriever_factory = retriever_factory
        self._retriever_lock = threading.Lock()  # concurrent first searches must not load the model twice
        # The reference date is server configuration, never a tool argument (DD-001).
        self.simulation_date: date = settings.simulation_date

    # ------------------------------------------------------------------ 1
    def search_policy_documents(self, query: Any, top_k: Any = None, document_id: Any = None, category: Any = None):
        def work():
            if document_id is not None:
                doc = str(document_id).strip().upper()
                if not (len(doc) == 7 and doc.startswith("POL-") and doc[4:].isdigit()):
                    raise ToolError(INVALID_ARGUMENT, "document_id must look like POL-001.")
            else:
                doc = None
            if category is not None and category not in _CATEGORIES:
                raise ToolError(INVALID_ARGUMENT, f"category must be one of {sorted(_CATEGORIES)}.")
            retriever = self._get_retriever()
            try:
                results = retriever.search(query, top_k=top_k, document_id=doc, category=category)
            except ValueError as exc:  # raised by Retriever.search for a bad query or top_k
                raise ToolError(INVALID_ARGUMENT, str(exc)) from None
            except Exception:  # noqa: BLE001
                log.exception("policy search failed")
                raise ToolError(INDEX_UNAVAILABLE, "The policy index could not be queried. Refer the question to HR.") from None
            if not results and doc is None and category is None:
                raise ToolError(INDEX_UNAVAILABLE, "The policy index is empty. Run scripts/build_index.py.")
            return {"results": results}

        return run_tool(SEARCH, work)

    def _get_retriever(self):
        with self._retriever_lock:
            if self._retriever is None:
                try:
                    factory = self._retriever_factory
                    if factory is None:
                        from rag.retriever import Retriever

                        factory = Retriever.from_settings
                    self._retriever = factory(self.settings)
                except Exception:  # noqa: BLE001 - missing optional dependency, model download failure, ...
                    log.exception("could not open the policy index")
                    raise ToolError(INDEX_UNAVAILABLE, "The policy index is unavailable. Refer the question to HR.") from None
            return self._retriever

    # ------------------------------------------------------------------ 2
    def lookup_employee_profile(self, employee_id: Any, year: Any = None):
        """The employees.json record plus the benefits record for `year` (default: the simulation year).

        `benefits` is None when no record exists for that year; callers must say so instead of guessing
        (BR-015). Remaining allowances are not recorded anywhere, so none is returned.
        """
        def work():
            emp = normalise_employee_id(employee_id)
            record = self.store.employee(emp)
            y = _year(year, self.simulation_date.year)
            benefits = self.store.benefits(emp, y)
            record["benefits"] = (
                {"year": y, "benefits_eligible": benefits.get("benefits_eligible"),
                 "wellness_allowance_chf": benefits.get("wellness_allowance_chf")}
                if benefits else None)
            return record

        return run_tool(PROFILE, work)

    # ------------------------------------------------------------------ 3
    def check_pto_balance(self, employee_id: Any, year: Any = None):
        def work():
            emp = normalise_employee_id(employee_id)
            self.store.employee(emp)  # EMPLOYEE_NOT_FOUND before anything else
            y = _year(year, self.simulation_date.year)
            record = self.store.pto(emp, y)
            if record is None:
                have = ", ".join(str(v) for v in self.store.years())
                raise ToolError(UNSUPPORTED_YEAR, f"There is no PTO record for {y}. The demonstration data covers: {have}. Refer other years to HR.")
            return record

        return run_tool(PTO_BALANCE, work)

    # ------------------------------------------------------------------ 4
    def check_policy_compliance(
        self, employee_id: Any = None, request_type: Any = None, start_date: Any = None, end_date: Any = None,
        requested_days: Any = None, destination_country: Any = None,
    ):
        return run_tool(COMPLIANCE, lambda: compliance.check_policy_compliance(
            self.store, self.simulation_date, employee_id=employee_id, request_type=request_type,
            start_date=start_date, end_date=end_date, requested_days=requested_days,
            destination_country=destination_country,
        ))

    # ------------------------------------------------------------------ 5
    def draft_hr_email(self, employee_id: Any, request_type: Any, recipient: Any = None, details: Any = None):
        return run_tool(EMAIL, lambda: emails.draft_hr_email(
            self.store, self.simulation_date, employee_id, request_type, recipient, details))

    # name -> bound method, used by the server and the tests
    def registry(self) -> Dict[str, Callable[..., Dict[str, Any]]]:
        return {
            SEARCH: self.search_policy_documents, PROFILE: self.lookup_employee_profile,
            PTO_BALANCE: self.check_pto_balance, COMPLIANCE: self.check_policy_compliance,
            EMAIL: self.draft_hr_email,
        }
