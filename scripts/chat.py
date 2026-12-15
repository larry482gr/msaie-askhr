#!/usr/bin/env python
"""Ask AskHR from the command line with the real stack: MCP server over stdio, the Chroma index, and
OpenRouter if OPENROUTER_API_KEY and OPENROUTER_MODEL are set (otherwise templates and retrieval only).

  python scripts/build_index.py                      # once
  python scripts/chat.py "I am employee E001. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager."
  python scripts/chat.py "How much PTO do I have?" --employee-id E001 --json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api import build_production_service  # noqa: E402
from rag.config import ConfigError, Settings  # noqa: E402
from app.service import ApiError  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("message")
    ap.add_argument("--employee-id")
    ap.add_argument("--session-id")
    ap.add_argument("--json", action="store_true", help="print the full API response")
    args = ap.parse_args()
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    service, bridge = build_production_service(settings)
    try:
        if not bridge.connected:
            print(f"error: the MCP server did not start ({bridge.start_error})", file=sys.stderr)
            return 1
        try:
            resp = bridge.run(service.ask(args.message, args.employee_id, args.session_id), 150)
        except ApiError as exc:
            print(f"[{exc.category} error] {exc.message}", file=sys.stderr)
            return 1
    finally:
        bridge.close()
    if args.json:
        print(json.dumps(resp, indent=2, ensure_ascii=False))
        return 0
    print(f"[{resp['status']} / {resp['intent']} / {resp['meta']['answer_source']} / {resp['meta']['latency_ms']} ms / engine {resp['meta']['engine']}]\n")
    print(resp["answer"])
    print("\nTool trace:")
    for t in resp["tool_trace"]:
        print(f"  {t['step']}. {t['tool']} [{t['status']}, {t['latency_ms']} ms] {t['output_summary']}")
    print("\nCitations:")
    for c in resp["citations"]:
        where = f"{c['document_id']} §{c['section_id']}" if c.get("section_id") else c["document_id"]
        print(f"  {c['label']} {where}")
    for w in resp["meta"]["warnings"]:
        print(f"warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
