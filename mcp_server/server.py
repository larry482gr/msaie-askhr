"""MCP server over stdio exposing the five AskHR tools (SRS SC-10, SC-11, FR-003).

    python -m mcp_server.server

stdout carries the protocol, so everything we log goes to stderr.
"""
import asyncio
import logging
import sys
from typing import Any, Dict, Optional

from rag.config import ConfigError, Settings

from .data import DataError
from .tools import ToolService

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

INSTRUCTIONS = (
    "AskHR tools for a fictional company. All tools are read-only: they never approve requests, send "
    "messages or change records. Every result is {ok, data|error, meta}."
)


def build_server(service: ToolService):
    """Tools are `async` and run the (blocking) service call in a worker thread. A synchronous tool would run on the
    protocol's event loop, so the first search (importing the embedding libraries and loading the model takes over a
    minute on Render's free CPU) would stop the server answering anything else, including the health check."""
    server = _Server("askhr", instructions=INSTRUCTIONS)

    @server.tool()
    async def search_policy_documents(
        query: str, top_k: Optional[int] = None, document_id: Optional[str] = None, category: Optional[str] = None
    ) -> Dict[str, Any]:
        """Search the HR policy documents (RAG). Returns passages with document ID, section and relevance score.
        Optional filters: document_id (e.g. POL-003) or category (pto, remote_work, international_work_tax,
        information_security, benefits, approvals). top_k is 1-20 (server default applies if omitted)."""
        return await asyncio.to_thread(service.search_policy_documents, query, top_k, document_id, category)

    @server.tool()
    async def lookup_employee_profile(employee_id: str, year: Optional[int] = None) -> Dict[str, Any]:
        """Return the synthetic employee profile (name, department, employment country, percentage, manager) and
        the benefits record for the year (eligibility and annual wellness allowance in CHF; null if there is none).
        Year defaults to the simulation year. Benefit spending and remaining allowances are not recorded."""
        return await asyncio.to_thread(service.lookup_employee_profile, employee_id, year)

    @server.tool()
    async def check_pto_balance(employee_id: str, year: Optional[int] = None) -> Dict[str, Any]:
        """Return the PTO record for an employee and calendar year (working days). Year defaults to the simulation year."""
        return await asyncio.to_thread(service.check_pto_balance, employee_id, year)

    @server.tool()
    async def check_policy_compliance(
        employee_id: Optional[str] = None,
        request_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        requested_days: Optional[int] = None,
        destination_country: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Assess a request against the business rules. request_type is 'pto' or 'international_remote_work'.
        Dates are ISO (YYYY-MM-DD). PTO needs requested_days (working days); international needs destination_country
        and derives calendar days from the dates (both ends counted). Never approves anything; missing inputs
        return status insufficient_information with the list of what to ask for."""
        return await asyncio.to_thread(
            service.check_policy_compliance, employee_id, request_type, start_date, end_date, requested_days, destination_country)

    @server.tool()
    async def draft_hr_email(
        employee_id: str, request_type: str, recipient: Optional[str] = None, details: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Draft (never send) an HR email. request_type is 'pto' or 'international_remote_work'; recipient is a
        name or role ('manager', 'HR'); details holds start_date, end_date, requested_days (pto) or
        destination_country (international). Figures come from the records, not from details."""
        return await asyncio.to_thread(service.draft_hr_email, employee_id, request_type, recipient, details)

    return server


def main() -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    try:
        service = ToolService(Settings.from_env())
    except (ConfigError, DataError) as exc:
        print(f"askhr mcp server: {exc}", file=sys.stderr)
        return 1
    build_server(service).run(transport="stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
