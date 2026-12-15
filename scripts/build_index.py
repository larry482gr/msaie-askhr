#!/usr/bin/env python
"""Build (or inspect) the policy index.

  python scripts/build_index.py --dump        parse only: print sections, no model, no index
  python scripts/build_index.py               build the Chroma index (downloads MiniLM on first run)
  python scripts/build_index.py --strategy plain --chunk-size 500 --chunk-overlap 50

Exit code 1 if any policy file was skipped (use --allow-skip to tolerate that locally).
Run this at deploy/build time so the service starts with the index already in place.
"""
import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.config import ConfigError, Settings  # noqa: E402
from rag.ingest import IngestError, build_chunks, build_index, discover, parse_file  # noqa: E402
from rag.loaders import DocumentLoadError  # noqa: E402
from rag.parsing import ParseError  # noqa: E402


def dump(settings: Settings) -> int:
    files, ignored = discover(settings.policy_dir)
    bad = 0
    for path in files:
        try:
            doc = parse_file(path, settings.policy_dir)
        except (DocumentLoadError, ParseError) as exc:
            print(f"\n{path.name}: SKIPPED - {exc}")
            bad += 1
            continue
        print(f"\n{doc.document_id} | {doc.title} | v{doc.version} ({doc.status}) | "
              f"effective {doc.effective_date} | {len(doc.sections)} sections")
        for s in doc.sections:
            print(f"  {s.section_id:<5} p{s.page}  {len(s.body):>4}c  {s.title}")
        for w in doc.warnings:
            print(f"  WARNING: {w}")
    if ignored:
        print(f"\nignored (not POL-nnn files): {', '.join(ignored)}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dump", action="store_true", help="parse and print sections only")
    ap.add_argument("--strategy", choices=["section", "plain"])
    ap.add_argument("--chunk-size", type=int)
    ap.add_argument("--chunk-overlap", type=int)
    ap.add_argument("--allow-skip", action="store_true", help="do not fail if a file is skipped")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()

    try:
        settings = Settings.from_env(
            chunking_strategy=args.strategy, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap
        )
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if args.dump:
            return dump(settings)

        from rag.embeddings import get_embedder
        from rag.store import ChromaStore

        embedder = get_embedder(settings)
        store = ChromaStore(settings.chroma_dir, settings.collection)
        report = build_index(settings, embedder, store)
    except IngestError as exc:
        print(f"index build failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report.__dict__, indent=2, default=str))
    else:
        print(f"collection {report.collection} | strategy={report.strategy} "
              f"size={report.chunk_size} overlap={report.chunk_overlap} | model={report.embedding_model}")
        for d in report.documents:
            print(f"  {d['document_id']}  {d['sections']:>3} sections -> {d['chunks']:>3} chunks  {d['file']}")
            for w in d["warnings"]:
                print(f"      WARNING: {w}")
        for s in report.skipped:
            print(f"  SKIPPED {s['file']}: {s['reason']}")
        print(f"{report.chunks_total} chunks indexed in {report.seconds}s -> {settings.chroma_dir}")
    return 0 if (report.ok or (args.allow_skip and report.documents)) else 1


if __name__ == "__main__":
    sys.exit(main())
