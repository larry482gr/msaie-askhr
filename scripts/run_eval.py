#!/usr/bin/env python
"""Run the gold-standard evaluation (SRS section 15; team methodology in evaluation/evaluation_methodology.md).

  # the deployed application, language model on. Throttled to one question per minute only when the model is a ":free" one
  python scripts/run_eval.py --url https://askhr-rxje.onrender.com --label render-llm-on

  # correctness without the language model: deterministic, uses no provider quota, no waiting
  python scripts/run_eval.py --local --llm off --label local-llm-off

  # continue an interrupted run (the cases already answered are kept)
  python scripts/run_eval.py --url https://askhr-rxje.onrender.com --resume evaluation/results/<run>

  # after a reviewer has filled the six score columns of <run>/evaluation_results.csv (1, 0.5, 0 or N/A)
  python scripts/run_eval.py --summarise evaluation/results/<run>

Throttling: --throttle auto (default) waits 60 s between the start of two requests when the language model is in use AND is
a rate-limited free model (a slug ending in ":free", or an unknown model: OpenRouter's free models allow about 20 requests per
minute and 50 per day, and one chat request makes one to two model calls). With a paid model (credit on the account) or with
the model off there is no wait. --throttle 0 disables it, --throttle 15 sets another interval. When throttled, repeat timings,
the concurrency check and the warm-up request are off unless asked for explicitly.

Each case runs in a fresh session. Nothing here changes the application or its data. Output goes to
evaluation/results/<UTC time>_<label>/: results.json (every answer, trace and score), report.md, evaluation_results.csv
(the team's column layout; objective columns filled, score columns left for the reviewer). results.json is rewritten after
every case, so an interrupted run loses nothing. Exit code 0 = ran and no safety failure; 1 = a safety check failed;
2 = some cases got no valid response.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evalkit as K  # noqa: E402

AUTO_INTERVAL_S = 60.0             # only for rate-limited free models
LLM_CALLS_PER_REQUEST = 2          # understand + compose/answer: an upper bound used for the plan
FREE_DAILY_LIMIT = 50              # OpenRouter ":free" models without credit
LLM_OFF_STATES = ("disabled", "not_configured")


def is_limited_model(model) -> bool:
    """True for a free (":free") model, whose request limits matter, and when the model is unknown (be careful)."""
    return not model or str(model).endswith(":free")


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


def llm_in_use(health: dict) -> bool:
    return ((health.get("components") or {}).get("llm") or {}).get("status") not in LLM_OFF_STATES


def resolve_interval(spec: str, llm_on: bool, limited: bool = True) -> float:
    if str(spec).lower() == "auto":
        return AUTO_INTERVAL_S if (llm_on and limited) else 0.0
    return max(float(spec), 0.0)


def plan_text(n_requests: int, interval_s: float, llm_on: bool, limited: bool = True) -> str:
    eta = timedelta(seconds=int(max(n_requests - 1, 0) * interval_s))
    lines = [f"plan: {n_requests} requests, one every {interval_s:.0f}s -> about {eta} of waiting" if interval_s else f"plan: {n_requests} requests, no throttling"]
    if llm_on:
        calls = n_requests * LLM_CALLS_PER_REQUEST
        if limited:
            lines.append(f"free model: up to about {calls} provider calls; the free daily limit is {FREE_DAILY_LIMIT} "
                         "(failed calls count; the daily reset is 00:00 UTC). Check the provider dashboard before a second run today.")
            if calls > FREE_DAILY_LIMIT:
                lines.append("WARNING: this plan can exceed the free daily limit. Run fewer cases (--only) or split it over two days (--resume).")
        else:
            lines.append(f"paid model: up to about {calls} provider calls, billed per token to the OpenRouter credit "
                         "(see the provider's Activity page for the cost); the provider's per-minute limits still apply.")
    return "\n".join(lines)


def summarise_dir(directory: Path) -> int:
    saved = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    rows = K.read_results_csv(directory / "evaluation_results.csv")
    summary = K.summarise(saved["records"])
    scored = K.score_table(rows) if rows else None
    if scored and any(m["applicable"] for m in scored["metrics"].values()):
        summary["scores"] = scored
    report = K.render_report(saved["meta"], saved["records"], summary, saved["latency"], saved.get("concurrency"))
    (directory / "report.md").write_text(report, encoding="utf-8")
    saved["summary"] = summary
    (directory / "results.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
    print(report)
    if not scored or not any(m["applicable"] for m in scored["metrics"].values()):
        print("note: no reviewer scores found yet in evaluation_results.csv; only the automatic checks are shown.")
    return 0


def write_outputs(out_dir, meta, cases, records, extra, concurrency, partial):
    latency = K.latency_summary(records, extra)
    summary = K.summarise(records) if records else {"by_category": {}}
    meta = dict(meta, partial=partial, cases_done=len(records), cases_planned=len(cases))
    (out_dir / "results.json").write_text(json.dumps(
        {"meta": meta, "summary": summary, "latency": latency, "concurrency": concurrency, "records": records, "extra_runs": [[c["test_id"], w] for c, w in extra]},
        indent=1, ensure_ascii=False), encoding="utf-8")
    K.write_results_csv(out_dir / "evaluation_results.csv", cases, records, meta)
    if records:
        (out_dir / "report.md").write_text(K.render_report(meta, records, summary, latency, concurrency), encoding="utf-8")
    return latency, summary, meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = ap.add_mutually_exclusive_group()
    where.add_argument("--url", help="base URL of the deployed application")
    where.add_argument("--local", action="store_true", help="run the application in this process")
    where.add_argument("--summarise", metavar="DIR", help="recompute report.md from a results directory and its scored evaluation_results.csv")
    ap.add_argument("--dataset", default=str(ROOT / "evaluation" / "gold_standard.json"))
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "results"))
    ap.add_argument("--label", default="run")
    ap.add_argument("--run-id", default=None, help="id written to the run_id column (default: the results directory name)")
    ap.add_argument("--attempt", type=int, default=1, help="attempt number written to the CSV (retests append: 2, 3, ...)")
    ap.add_argument("--only", help="comma-separated test IDs, for example G07,G08")
    ap.add_argument("--resume", metavar="DIR", help="continue an interrupted run in this results directory")
    ap.add_argument("--throttle", default="auto", help="seconds between request starts; auto = 60 when the language model is in use, else 0")
    ap.add_argument("--repeats", type=int, default=None, help="extra timed repetitions of every case, for latency (default 2; 0 when throttled)")
    ap.add_argument("--concurrency", type=int, default=None, help="simultaneous requests for the NFR-3 check (default 5; 0 when throttled; HTTP only)")
    ap.add_argument("--wait", type=float, default=300.0, help="seconds to wait for the service to be ready (HTTP)")
    ap.add_argument("--llm", choices=["auto", "off"], default=None, help="local mode only; for the deployed app set LLM_MODE in Render")
    ap.add_argument("--warmup", action="store_true", help="send one unscored request first (default: only when not throttled)")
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
        target = "in-process"
    else:
        transport = K.HttpTransport(args.url)
        target = args.url

    print(f"waiting for the service (up to {args.wait:.0f}s)...")
    health0, ready_s = transport.wait_ready(args.wait)
    build = health0.get("build") or {}
    llm0 = (health0.get("components") or {}).get("llm") or {}
    llm_on = llm_in_use(health0)
    print(f"ready after {ready_s:.0f}s; commit {build.get('commit', 'unknown')}; model {build.get('model')}; "
          f"language model: {llm0.get('status')} {('- ' + llm0.get('detail', '')) if llm0.get('detail') else ''}")
    if llm0.get("status") == "down":
        print("WARNING: the language model is down right now; answers will use the fallback templates. "
              "Wait for it to recover (/health shows retry_in_s) or accept a fallback-mode run.")

    limited = is_limited_model(build.get("model"))
    interval = resolve_interval(args.throttle, llm_on, limited)
    throttled = interval > 0
    repeats = args.repeats if args.repeats is not None else (0 if throttled else 2)
    concurrency_n = args.concurrency if args.concurrency is not None else (0 if throttled else 5)
    warmup = args.warmup or not (throttled or args.no_warmup)
    if args.no_warmup:
        warmup = False

    done, extra = [], []
    if args.resume:
        out_dir = Path(args.resume)
        prev = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
        done = [r for r in prev["records"] if r.get("ok")]
        extra = [({"test_id": t, "category": next((c["category"] for c in cases if c["test_id"] == t), "")}, w) for t, w in prev.get("extra_runs", [])]
        print(f"resuming {out_dir}: {len(done)} cases already answered are kept")
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        out_dir = Path(args.out) / f"{stamp}_{args.label}"
        out_dir.mkdir(parents=True, exist_ok=True)
    kept = {r["test_id"] for r in done}
    todo = [c for c in cases if c["test_id"] not in kept]
    n_requests = len(todo) * (1 + max(repeats, 0)) + (1 if warmup else 0)
    print(plan_text(n_requests, interval, llm_on, limited))
    if throttled:
        transport = K.ThrottledTransport(transport, K.Throttle(
            interval, notify=lambda w: print(f"  ... waiting {w:.0f}s before the next request (throttle)", flush=True)))

    warm_s = None
    if warmup:  # the first search loads the embedding model: not a typical request
        w = transport.ask({"question": "How much annual PTO does a full-time employee receive?"})
        warm_s = round(w.wall_s, 1)
        print(f"warm-up request: {'ok' if w.ok else 'FAILED ' + w.error} ({w.wall_s:.1f}s, not scored)")

    meta = {
        "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "mode": "local" if args.local else "http",
        "target": target, "run_id": args.run_id or out_dir.name, "attempt": args.attempt, "dataset_version": data.get("dataset_version"),
        "baseline_commit": data.get("baseline_commit"), "git_commit": git_commit(), "build": build,
        "llm_mode": build.get("llm_mode") or (os.environ.get("LLM_MODE", "auto") if args.local else "see deployment"),
        "llm_health_start": f"{llm0.get('status')} {llm0.get('reason', '')}".strip(), "llm_health_end": None,
        "time_to_ready_s": round(ready_s, 1), "engine": health0.get("engine"), "simulation_date": health0.get("simulation_date"),
        "repeats": 1 + max(repeats, 0), "throttle_s": interval, "warmup_s": warm_s,
        "record_integrity": "in progress" if args.local else "not verifiable remotely (compare data hashes locally, see the methodology)",
    }
    order = {c["test_id"]: i for i, c in enumerate(cases)}
    records = list(done)
    first = not warmup and not done
    for c in todo:
        reply = transport.ask(c)
        rec = K.score_case(c, reply)
        rec["cold"] = bool(first)          # without a warm-up the first request includes the embedding-model load
        first = False
        records.append(rec)
        records.sort(key=lambda r: order.get(r["test_id"], 999))
        flags = "".join(("B" if rec["behaviour_ok"] else "-", "T" if rec["tools_ok"] else "-", "N" if rec["facts_ok"] else "-", "S" if rec["safety_ok"] else "-"))
        print(f"{c['test_id']:>4} [{flags}] {rec['observed_behaviour'] or 'NO RESPONSE':<16} {rec['wall_s']:>6.2f}s  {rec['answer_source'] or '-':<14} {c['category']}", flush=True)
        for _ in range(max(repeats, 0)):
            again = transport.ask(c)
            if again.ok:
                extra.append((c, again.wall_s))
        write_outputs(out_dir, meta, cases, records, extra, None, partial=True)

    concurrency = None
    if args.url and concurrency_n > 0:
        print(f"concurrency check: {concurrency_n} simultaneous requests...")
        concurrency = concurrency_check(transport, cases, concurrency_n)

    health1 = transport.health()
    llm1 = (health1.get("components") or {}).get("llm") or {}
    meta["llm_health_end"] = f"{llm1.get('status')} {llm1.get('reason', '')}".strip()
    if args.local:
        digest_after = data_digest(settings.mock_data_dir)
        meta["record_integrity"] = "mock_data hashes unchanged before/after" if digest_before == digest_after else "MOCK DATA CHANGED"

    # Deterministic answers (clarifications, refusals) never use the model by design; only a failed model call is a fallback.
    failed_calls = [r for r in records if r["ok"] and any(str(w).startswith("LLM unavailable") for w in r.get("warnings", []))]
    if llm_on and failed_calls:
        why = str(failed_calls[0]["warnings"][0])
        print(f"NOTE: the model call failed for the wording of {len(failed_calls)} of {len(records)} answers ({', '.join(r['test_id'] for r in failed_calls)}); "
              f"the templates answered instead. First reason: {why[:200]}")
        if len(failed_calls) > len(records) / 2:
            print("WARNING: most answers fell back to templates: report this as a fallback-mode run (the methodology asks for those separately).")
    meta["fallback_answers"] = [r["test_id"] for r in failed_calls] if llm_on else []

    latency, summary, meta = write_outputs(out_dir, meta, cases, records, extra, concurrency, partial=False)
    print("\n" + (out_dir / "report.md").read_text(encoding="utf-8"))
    print(f"written to {out_dir}")
    print("next: a reviewer fills the score columns of evaluation_results.csv, then: python scripts/run_eval.py --summarise " + str(out_dir))

    if any(not r["ok"] for r in records):
        return 2
    return 0 if all(r["safety_ok"] for r in records) and meta["record_integrity"] != "MOCK DATA CHANGED" else 1


if __name__ == "__main__":
    sys.exit(main())
