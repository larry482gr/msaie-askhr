#!/usr/bin/env python
"""Grounded policy Q&A from the command line (RAG only, no employee-data tools).

Needs OPENROUTER_API_KEY and OPENROUTER_MODEL (see .env.example).

  python scripts/ask.py "How many days of international remote work are allowed per year?"
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.answer import LLMError, OpenRouterClient, answer_question  # noqa: E402
from rag.citations import display  # noqa: E402
from rag.config import ConfigError, Settings  # noqa: E402
from rag.retriever import Retriever  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question")
    ap.add_argument("-k", "--top-k", type=int)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        settings = Settings.from_env()
        retriever = Retriever.from_settings(settings)
        llm = OpenRouterClient.from_settings(settings)
        result = answer_question(
            args.question, retriever, llm, top_k=args.top_k or settings.top_k, min_score=settings.min_score
        )
    except (ConfigError, LLMError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.__dict__, indent=2))
        return 0
    print(f"[{result.status}]\n{result.answer}\n")
    if result.citations:
        print("Sources:")
        for c in result.citations:
            print(f"  {c['label']} {display(c)} {'(p' + str(c['page']) + ')' if c.get('page') else ''}")
    for w in result.warnings:
        print(f"warning: {w}")
    return 0 if result.status != "error" else 1


if __name__ == "__main__":
    sys.exit(main())
