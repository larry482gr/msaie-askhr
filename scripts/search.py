#!/usr/bin/env python
"""Query the index from the command line.

  python scripts/search.py "How many international remote work days are allowed?" -k 4
  python scripts/search.py "VPN" --doc POL-002
  python scripts/search.py "wellness allowance" --category benefits --json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.config import ConfigError, Settings  # noqa: E402
from rag.retriever import Retriever  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("-k", "--top-k", type=int)
    ap.add_argument("--doc", dest="document_id")
    ap.add_argument("--category")
    ap.add_argument("--strategy", choices=["section", "plain"])
    ap.add_argument("--chunk-size", type=int)
    ap.add_argument("--chunk-overlap", type=int)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        settings = Settings.from_env(
            chunking_strategy=args.strategy, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap
        )
        results = Retriever.from_settings(settings).search(
            args.query, top_k=args.top_k, document_id=args.document_id, category=args.category
        )
    except (ConfigError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    if not results:
        print("no results (is the index built? run scripts/build_index.py)")
        return 1
    for i, r in enumerate(results, 1):
        print(f"{i}. {r['score']:.3f}  {r['document_id']} §{r['section_id']}  {r['section_title']}" + (f"  (p{r['page']})" if r["page"] else ""))
        print(f"   {r['text'][:200]}{'...' if len(r['text']) > 200 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
