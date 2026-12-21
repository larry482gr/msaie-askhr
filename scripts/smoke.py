#!/usr/bin/env python
"""Deployment smoke test (SRS 14.7 startup, MCP and workflow validation; 15.11 deployment validation).

  python scripts/smoke.py http://127.0.0.1:8000
  python scripts/smoke.py https://your-service.onrender.com --wait 240
  python scripts/smoke.py https://your-service.onrender.com --wait 900 --expect-commit 3f2a9c1

--expect-commit makes the script wait until /health reports that commit (build.commit, from Render's RENDER_GIT_COMMIT).
After a deploy request the old version keeps answering while the new one builds; without this the checks can run against
the old instance and fail with a gateway error (502) when Render swaps instances.

Standard library only, so it runs anywhere. It waits for the service to wake up (free-tier cold start), then checks
/health, /personas, a validation error, and the international remote work workflow for E002 (42 calendar days against a
limit of 30, excess 12, exception review, no claim of approval). Exit code 0 = all checks passed.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request

E002_PROMPT = ("I am employee E002, based in Germany. Can I work remotely from Spain for six weeks, "
               "from 2 November to 13 December 2026 inclusive?")
SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{10,}|Bearer\s+[A-Za-z0-9._-]{10,}|OPENROUTER_API_KEY\s*=\s*\S+")


def call(base: str, path: str, body=None, timeout: float = 190.0):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, raw
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def wait_until_ready(base: str, wait_s: float, expect_commit: str = "") -> dict:
    deadline, last, announced = time.time() + wait_s, "no response", 0.0
    want = expect_commit.strip().lower()[:7]
    while time.time() < deadline:
        try:
            status, raw = call(base, "/health", timeout=20)
            health = json.loads(raw)
            seen = str((health.get("build") or {}).get("commit", "unknown")).lower()
            warming = health.get("components", {}).get("retrieval", {}).get("status") == "warming"
            has_build = "commit" in (health.get("build") or {})
            if status == 200 and not warming and want and not has_build:
                last = "the running version does not report a build yet (still the previous deploy)"
            elif status == 200 and not warming and want and seen == "unknown":
                print("note: the platform does not report its commit, so the deployed version cannot be verified; continuing", flush=True)
                return health
            elif status == 200 and not warming and want and seen != want:
                last = f"running commit {seen}, waiting for {want}"
            if status == 200 and not warming and (not want or seen == want):
                return health
            if not last.startswith(("the running", "running commit")):
                last = f"HTTP {status}, status={health.get('status')}, commit={seen}" + (f" (waiting for {want})" if want and seen != want else "")
        except Exception as exc:  # noqa: BLE001 - cold start: connection refused, timeouts, 502 pages
            last = f"{type(exc).__name__}"
        if time.time() - announced > 30:
            print(f"waiting for the service... {last}", flush=True)
            announced = time.time()
        time.sleep(5)
    raise SystemExit(f"FAIL: service not ready within {wait_s:.0f}s (last: {last})")


def chat_with_retry(base: str, body: dict, attempts: int = 10, pause_s: float = 20.0):
    """A gateway error (502/503/504) while the platform swaps instances is retried; anything else is returned as it is."""
    for n in range(1, attempts + 1):
        status, raw = call(base, "/chat", body)
        if status not in (502, 503, 504) or n == attempts:
            return status, raw
        print(f"note: HTTP {status} from the gateway, retrying in {pause_s:.0f}s ({n}/{attempts - 1})", flush=True)
        time.sleep(pause_s)
    return status, raw


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--wait", type=float, default=180.0, help="seconds to wait for the service to become ready")
    ap.add_argument("--expect-commit", default="", help="wait until /health reports this commit (full or short id)")
    ap.add_argument("--require-llm", action="store_true", help="fail if the language model is not configured and working")
    args = ap.parse_args()
    base = args.url.rstrip("/")
    failures, seen_text = [], []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    health = wait_until_ready(base, args.wait, args.expect_commit)
    seen_text.append(json.dumps(health))
    comps = health.get("components", {})
    check("health: application and MCP are up", comps.get("application", {}).get("status") == "up" and comps.get("mcp", {}).get("status") == "up", json.dumps(comps))
    check("health: policy index is available", comps.get("vector_db", {}).get("status") == "up", json.dumps(comps.get("vector_db")))

    status, raw = call(base, "/personas")
    seen_text.append(raw)
    ids = [p.get("employee_id") for p in (json.loads(raw).get("personas", []) if status == 200 else [])]
    check("personas: E001 to E005 listed", status == 200 and {"E001", "E002", "E003", "E004", "E005"} <= set(ids), f"HTTP {status}")

    status, raw = call(base, "/chat", {"message": ""})
    check("validation: empty message is rejected with 400", status == 400 and json.loads(raw).get("category") == "validation", f"HTTP {status}")

    status, raw = chat_with_retry(base, {"message": E002_PROMPT})
    seen_text.append(raw)
    body = json.loads(raw) if raw.startswith("{") else {}
    answer = body.get("answer", "")
    tools = [t.get("tool") for t in body.get("tool_trace", [])]
    check("chat: workflow 2 answered", status == 200 and body.get("status") == "answered" and body.get("intent") == "international_remote_work", f"HTTP {status} {raw[:200]}")
    check("chat: 42 days, limit 30, excess 12", all(re.search(rf"\b{n}\b", answer) for n in ("42", "30", "12")), answer[:200])
    check("chat: exception review mentioned, nothing approved", "exception review" in answer.lower() and not re.search(r"\b(is|has been) approved\b", answer, re.I))
    check("chat: lookup and compliance tools were used", "lookup_employee_profile" in tools and "check_policy_compliance" in tools, str(tools))
    check("chat: employee record is cited", any(c.get("source_type") == "employee_record" for c in body.get("citations", [])))
    check("chat: legal and tax boundary stated", "legal" in answer.lower() and "tax" in answer.lower())
    if args.require_llm:
        check("llm: answer wording came from the model", body.get("meta", {}).get("answer_source") == "llm", json.dumps(body.get("meta")))

    check("no secrets in any response", not any(SECRET_PATTERN.search(t) for t in seen_text))
    print(f"\n{len(failures)} failed" if failures else "\nall checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
