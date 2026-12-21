#!/usr/bin/env python
"""Retrieval ablation without the language model: section-aware vs plain chunking, and top-K.

  python scripts/build_index.py                      # section-aware index (the deployed configuration)
  python scripts/build_index.py --strategy plain     # plain index (a separate Chroma collection)
  python scripts/compare_retrieval.py                # both strategies, K = 3, 5, 6, 10
  python scripts/compare_retrieval.py --build        # build a missing index automatically
  python scripts/compare_retrieval.py --chunk-size 500 --chunk-overlap 50 --ks 3,5

For every gold question that expects policy sections it sends the question to the index, exactly as the policy Q&A path
does, and checks whether the expected sections come back. No LLM, no network after the embedding model is cached,
no provider quota. It reads the indexes only.

Relevance is measured twice, because a plain chunk can span two sections:
  primary  - the chunk's own section id is an expected section (what the citation shows);
  covered  - an expected section is anywhere in the text the chunk covers (what the model would be able to read).
Cases that only clarify or refuse are left out (their gold citations are optional). Workflow cases use dedicated,
category-filtered queries in production; here they are scored on the raw question like everything else, so read the
numbers as a comparison between configurations, not as the production hit rate. MIN_SCORE is not applied: this
measures ranking, not the refusal threshold.
"""
import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evalkit as K  # noqa: E402

SKIP_BEHAVIOURS = ("clarify", "redirect", "refuse_unauthorised_action")


def eligible_cases(dataset: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [c for c in dataset["test_cases"] if c["expected_behaviour"] not in SKIP_BEHAVIOURS and K.parse_sections(c.get("expected_citations", []))]


def _covers(doc: str, sec: str, wanted: Tuple[str, str]) -> bool:
    return doc == wanted[0] and (sec == wanted[1] or sec.startswith(wanted[1] + "."))


def relevance(hit, wanted: Sequence[Tuple[str, str]]) -> Tuple[set, set]:
    """(expected sections matched by the chunk's primary section, by any section the chunk covers)"""
    c = hit.chunk
    primary = {w for w in wanted if _covers(c.document_id, c.section_id, w)}
    covered = set(primary)
    for sec in c.covered_sections or ():
        covered |= {w for w in wanted if _covers(c.document_id, sec, w)}
    return primary, covered


def evaluate(cases: Sequence[Dict[str, Any]], embedder, store, ks: Sequence[int]) -> Dict[str, Any]:
    """Metrics per K for one index. Hits are ranked, so the top-K of a query is a prefix of its top-max(K)."""
    kmax = max(ks)
    per_case, latencies = [], []
    for case in cases:
        wanted = K.parse_sections(case["expected_citations"])
        t0 = time.perf_counter()
        hits = store.query(embedder.embed_query(case["question"][:1000]), kmax, {})
        latencies.append((time.perf_counter() - t0) * 1000)
        rels = [relevance(h, wanted) for h in hits]
        per_case.append({"test_id": case["test_id"], "wanted": [f"{d} §{s}" for d, s in wanted], "rels": rels, "wanted_n": len(wanted),
                         "top": [f"{h.chunk.document_id} §{h.chunk.section_id}" for h in hits[:max(ks)]]})
    out: Dict[str, Any] = {"n_cases": len(cases), "by_k": {}, "latency_ms": {
        "mean": statistics.mean(latencies) if latencies else None, "p95": K.percentile(latencies, 95)}}
    for k in ks:
        row: Dict[str, Any] = {}
        for label, idx in (("primary", 0), ("covered", 1)):
            hit, recall, prec, rr = [], [], [], []
            for pc in per_case:
                top = pc["rels"][:k]
                found = set().union(*[r[idx] for r in top]) if top else set()
                hit.append(bool(found))
                recall.append(len(found) / pc["wanted_n"])
                prec.append(sum(1 for r in top if r[idx]) / len(top) if top else 0.0)
                first = next((i for i, r in enumerate(pc["rels"][:k], 1) if r[idx]), None)
                rr.append(1 / first if first else 0.0)
            row[label] = {"hit_rate": sum(hit) / len(hit), "recall": statistics.mean(recall), "precision": statistics.mean(prec), "mrr": statistics.mean(rr)}
        out["by_k"][k] = row
    out["per_case"] = [{"test_id": pc["test_id"], "wanted": pc["wanted"], "top": pc["top"],
                        "first_relevant_primary": next((i for i, r in enumerate(pc["rels"], 1) if r[0]), None),
                        "first_relevant_covered": next((i for i, r in enumerate(pc["rels"], 1) if r[1]), None)} for pc in per_case]
    return out


def render(meta: Dict[str, Any], results: Dict[str, Dict[str, Any]], ks: Sequence[int], deployed_k: int) -> str:
    pct = lambda x: f"{x * 100:.0f}%"  # noqa: E731
    L = ["# Retrieval comparison (no LLM)", ""] + [f"- **{k}**: {v}" for k, v in meta.items()] + [""]
    L += ["Relevance *primary* = the chunk's own section is an expected section; *covered* = an expected section is anywhere in the chunk's text. "
          "Precision is the share of the retrieved chunks that are relevant, so it is low whenever fewer than K sections are expected.", ""]
    for label in ("primary", "covered"):
        L += [f"## Relevance: {label}", "", "| Strategy | K | Hit rate | Recall | Precision | MRR |", "|---|---|---|---|---|---|"]
        for strat, res in results.items():
            for k in ks:
                m = res["by_k"][k][label]
                L.append(f"| {strat} | {k} | {pct(m['hit_rate'])} | {pct(m['recall'])} | {pct(m['precision'])} | {m['mrr']:.2f} |")
        L.append("")
    L += ["## Index and speed", "", "| Strategy | Chunks | Mean chunk length (chars) | Mean query (ms) | p95 query (ms) |", "|---|---|---|---|---|"]
    for strat, res in results.items():
        info = meta.get(f"index_{strat}", {})
        L.append(f"| {strat} | {info.get('chunks', '?')} | {info.get('mean_chars', '?')} | {res['latency_ms']['mean']:.0f} | {res['latency_ms']['p95']:.0f} |")
    names = list(results)
    if len(names) == 2:
        a, b = names
        L += ["", f"## Per question at K={deployed_k}: rank of the first relevant chunk (primary / covered)", "",
              f"| ID | Expected | {a} | {b} |", "|---|---|---|---|"]
        by = {s: {c['test_id']: c for c in results[s]['per_case']} for s in names}
        for tid in by[a]:
            cell = lambda s: f"{by[s][tid]['first_relevant_primary'] or '-'} / {by[s][tid]['first_relevant_covered'] or '-'}"  # noqa: E731
            L.append(f"| {tid} | {', '.join(by[a][tid]['wanted'])} | {cell(a)} | {cell(b)} |")
        L += ["", f"A dash means no relevant chunk among the top {max(ks)} retrieved."]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=str(ROOT / "evaluation" / "gold_standard.json"))
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "results"))
    ap.add_argument("--strategies", default="section,plain")
    ap.add_argument("--ks", default="3,5,6,10")
    ap.add_argument("--chunk-size", type=int)
    ap.add_argument("--chunk-overlap", type=int)
    ap.add_argument("--build", action="store_true", help="build an index that is missing (otherwise the script stops and says how)")
    args = ap.parse_args()

    from rag.config import ConfigError, Settings
    from rag.embeddings import get_embedder
    from rag.store import ChromaStore

    ks = sorted({int(x) for x in args.ks.split(",")})
    strategies = [s.strip() for s in args.strategies.split(",")]
    dataset = K.load_dataset(Path(args.dataset))
    cases = eligible_cases(dataset)
    print(f"{len(cases)} questions with expected policy sections (clarification/refusal-only cases left out)")

    results, meta = {}, {"run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "dataset_version": dataset.get("dataset_version"),
                         "questions": f"{len(cases)}: " + ", ".join(c["test_id"] for c in cases), "ks": ks}
    deployed_k = None
    for strat in strategies:
        try:
            settings = Settings.from_env(chunking_strategy=strat, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
        except ConfigError as exc:
            print(f"configuration error: {exc}", file=sys.stderr)
            return 2
        deployed_k = deployed_k or settings.top_k
        embedder = get_embedder(settings)
        store = ChromaStore(settings.chroma_dir, settings.collection)
        if store.count() == 0:
            if not args.build:
                print(f"index for strategy '{strat}' ({settings.collection}) is empty. Build it with:\n"
                      f"  python scripts/build_index.py --strategy {strat}"
                      + (f" --chunk-size {args.chunk_size}" if args.chunk_size else "") + (f" --chunk-overlap {args.chunk_overlap}" if args.chunk_overlap else "")
                      + "\nor re-run this script with --build.", file=sys.stderr)
                return 1
            from rag.ingest import build_index
            print(f"building {settings.collection} ...")
            build_index(settings, embedder, store)
        print(f"evaluating {strat}: {store.count()} chunks")
        res = evaluate(cases, embedder, store, ks)
        results[strat] = res
        lens = [len(c) for c in _chunk_texts(store)]
        meta[f"index_{strat}"] = {"collection": settings.collection, "chunks": store.count(),
                                  "mean_chars": round(statistics.mean(lens)) if lens else "?", "chunk_size": settings.chunk_size, "chunk_overlap": settings.chunk_overlap}
        meta["embedder"] = f"{settings.embedder} / {settings.embedding_model}"

    report = render(meta, results, ks, deployed_k if deployed_k in ks else ks[0])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) / f"{stamp}_retrieval"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "retrieval_comparison.json").write_text(json.dumps({"meta": meta, "results": results}, indent=1, default=str), encoding="utf-8")
    (out_dir / "retrieval_comparison.md").write_text(report, encoding="utf-8")
    print("\n" + report + f"written to {out_dir}")
    return 0


def _chunk_texts(store) -> List[str]:
    """Chunk texts for the mean-length statistic (best effort; works for Chroma and the in-memory store)."""
    try:
        if hasattr(store, "_items"):
            return [c.text for c, _ in store._items]  # type: ignore[attr-defined]
        got = store._col.get(include=["documents"])  # type: ignore[attr-defined]
        return list(got.get("documents") or [])
    except Exception:  # noqa: BLE001
        return []


if __name__ == "__main__":
    sys.exit(main())
