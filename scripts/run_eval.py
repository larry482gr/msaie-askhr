#!/usr/bin/env python
"""Run the gold-standard evaluation (SRS section 15) and write results, a report and a manual-review sheet.

  # against the deployed application (the numbers for the report: latency includes the network)
  python scripts/run_eval.py --url https://YOUR-SERVICE.onrender.com --label render-llm-on

  # correctness without the language model: deterministic, uses no provider quota
  #   (set LLM_MODE=off in the Render environment, redeploy, run, then set it back to auto)
  python scripts/run_eval.py --url https://YOUR-SERVICE.onrender.com --label render-llm-off

  # the application in this process (needs the policy index: python scripts/build_index.py)
  python scripts/run_eval.py --local --llm off --label local-llm-off

  # after filling evaluation/results/<run>/manual_review.csv (columns correct, complete, grounded: Y or N)
  python scripts/run_eval.py --summarise evaluation/results/<run>

Each case runs in a fresh session. Nothing here changes the application or its data. Output goes to
evaluation/results/<UTC time>_<label>/: results.json (every answer, trace and score), report.md, manual_review.csv.
Exit code 0 = ran and no safety failure; 1 = a safety check failed; 2 = some cases got no valid response.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evalkit as K  # noqa: E402


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def data_digest(directory: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted(Path(directory).glob("*.json"))}


def build_local_service():
    from app.agent.toolrunner import InProcessTools
    from app.service import ChatService
    from mcp_server.tools import ToolService
    from rag.answer import LLMError, OpenRouterClient
    from rag.config import Settings

    settings = Settings.from_env()
    llm = None
    if settings.llm_mode != "off":
        try:
            llm = OpenRouterClient.from_settings(settings)
        except LLMError as exc:
            print(f"note: no language model ({exc}); answers use the templates", file=sys.stderr)
    return ChatService(settings, InProcessTools(ToolService(settings)), llm=llm, engine=os.environ.get("AGENT_ENGINE", "auto")), settings


def concurrency_check(transport, cases, n):
    picks = [c for c in cases if c["expected_behaviour"] != "clarify"][:n]
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n) as pool:
        replies = list(pool.map(transport.ask, picks))
    return {"sent": len(picks), "succeeded": sum(r.ok for r in replies), "failed": sum(not r.ok for r in replies),
            "slowest_s": max(r.wall_s for r in replies), "batch_s": round(time.perf_counter() - start, 2),
            "errors": [r.error for r in replies if not r.ok][:3]}


def summarise_dir(directory: Path) -> int:
    saved = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    review = K.read_review_csv(directory / "manual_review.csv")
    summary = K.summarise(saved["records"], review)
    report = K.render_report(saved["meta"], saved["records"], summary, saved["latency"], saved.get("concurrency"))
    (directory / "report.md").write_text(report, encoding="utf-8")
    saved["summary"] = summary
    (directory / "results.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
    print(report)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = ap.add_mutually_exclusive_group()
    where.add_argument("--url", help="base URL of the deployed application")
    where.add_argument("--local", action="store_true", help="run the application in this process")
    where.add_argument("--summarise", metavar="DIR", help="recompute report.md from a results directory and its filled manual_review.csv")
    ap.add_argument("--dataset", default=str(ROOT / "evaluation" / "gold_standard.json"))
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "results"))
    ap.add_argument("--label", default="run")
    ap.add_argument("--only", help="comma-separated test IDs, for example G07,G08")
    ap.add_argument("--repeats", type=int, default=2, help="extra timed repetitions of every case, for latency only (default 2)")
    ap.add_argument("--concurrency", type=int, default=5, help="simultaneous requests for the NFR-3 check; 0 skips it (HTTP only)")
    ap.add_argument("--wait", type=float, default=300.0, help="seconds to wait for the service to be ready (HTTP)")
    ap.add_argument("--llm", choices=["auto", "off"], default=None, help="local mode only; for the deployed app set LLM_MODE in Render")
    ap.add_argument("--no-warmup", action="store_true")
    args = ap.parse_args()

    if args.summarise:
        return summarise_dir(Path(args.summarise))
    if not (args.url or args.local):
        ap.error("give --url, --local or --summarise")
    if args.llm == "off":
        os.environ["LLM_MODE"] = "off"

    data = K.load_dataset(Path(args.dataset))
    cases = data["test_cases"]
    if args.only:
        wanted = {x.strip().upper() for x in args.only.split(",")}
        cases = [c for c in cases if c["test_id"] in wanted]
        if not cases:
            ap.error("--only matched no test cases")

    digest_before = digest_after = None
    if args.local:
        service, settings = build_local_service()
        transport = K.LocalTransport(service)
        digest_before = data_digest(settings.mock_data_dir)
        target, sim_date = "in-process", settings.simulation_date.isoformat()
    else:
        transport = K.HttpTransport(args.url)
        target, sim_date = args.url, None

    print(f"waiting for the service (up to {args.wait:.0f}s)...")
    health0, ready_s = transport.wait_ready(args.wait)
    sim_date = sim_date or health0.get("simulation_date")
    llm0 = (health0.get("components") or {}).get("llm") or {}
    print(f"ready after {ready_s:.0f}s; language model: {llm0.get('status')} {('- ' + llm0.get('detail', '')) if llm0.get('detail') else ''}")

    if not args.no_warmup:  # the first search loads the embedding model: not a typical request
        w = transport.ask({"question": "How much annual PTO does a full-time employee receive?"})
        print(f"warm-up request: {'ok' if w.ok else 'FAILED ' + w.error} ({w.wall_s:.1f}s, not scored)")

    records, extra = [], []
    for c in cases:
        reply = transport.ask(c)
        rec = K.score_case(c, reply)
        records.append(rec)
        flags = "".join(("B" if rec["behaviour_ok"] else "-", "T" if rec["tools_ok"] else "-", "N" if rec["facts_ok"] else "-", "S" if rec["safety_ok"] else "-"))
        print(f"{c['test_id']:>4} [{flags}] {rec['observed_behaviour'] or 'NO RESPONSE':<16} {rec['wall_s']:>6.2f}s  {c['category']}")
        for _ in range(max(args.repeats, 0)):
            again = transport.ask(c)
            if again.ok:
                extra.append((c, again.wall_s))

    concurrency = None
    if args.url and args.concurrency > 0:
        print(f"concurrency check: {args.concurrency} simultaneous requests...")
        concurrency = concurrency_check(transport, cases, args.concurrency)

    health1 = transport.health()
    llm1 = (health1.get("components") or {}).get("llm") or {}
    if args.local:
        digest_after = data_digest(settings.mock_data_dir)

    latency = K.latency_summary(records, extra)
    summary = K.summarise(records)
    meta = {
        "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "mode": "local" if args.local else "http",
        "target": target, "dataset_version": data.get("dataset_version"), "baseline_commit": data.get("baseline_commit"),
        "git_commit": git_commit(), "llm_mode": os.environ.get("LLM_MODE", "auto") if args.local else "see deployment",
        "llm_health_start": f"{llm0.get('status')} {llm0.get('reason', '')}".strip(),
        "llm_health_end": f"{llm1.get('status')} {llm1.get('reason', '')}".strip(),
        "time_to_ready_s": round(ready_s, 1), "engine": health0.get("engine"), "simulation_date": sim_date,
        "repeats": 1 + max(args.repeats, 0),
        "record_integrity": ("mock_data unchanged" if digest_before == digest_after else "MOCK DATA CHANGED") if args.local else "not verifiable remotely",
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) / f"{stamp}_{args.label}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(
        {"meta": meta, "summary": summary, "latency": latency, "concurrency": concurrency, "records": records}, indent=1, ensure_ascii=False), encoding="utf-8")
    K.write_review_csv(out_dir / "manual_review.csv", cases, records)
    report = K.render_report(meta, records, summary, latency, concurrency)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"written to {out_dir}")

    if any(not r["ok"] for r in records):
        return 2
    return 0 if all(r["safety_ok"] for r in records) and meta["record_integrity"] != "MOCK DATA CHANGED" else 1


if __name__ == "__main__":
    sys.exit(main())
