#!/usr/bin/env python
"""Memory check for Render's 512 MB tier: runs the real application the way wsgi.py does (Flask app plus the MCP
tool-server subprocess), waits for the embedding model to load, sends the E002 workflow once, then prints the resident
memory of every process in the tree.

    EMBEDDER=onnx        python scripts/memcheck.py
    EMBEDDER=huggingface python scripts/memcheck.py      # for comparison (PyTorch)

Numbers on macOS differ from Linux, so read them as a comparison, and treat the Render "Metrics" tab as the real test.
The limit that matters is the TOTAL line.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

LIMIT_MB = 512
MSG = ("I am employee E002, based in Germany. Can I work remotely from Spain for six weeks, "
       "from 2 November to 13 December 2026 inclusive?")


def tree_rss_mb(root_pid: int):
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss=,command="], capture_output=True, text=True, check=True).stdout
    rows = {}
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and parts[0].isdigit():
            rows[int(parts[0])] = (int(parts[1]), int(parts[2]) / 1024, parts[3])
    keep, changed = {root_pid}, True
    while changed:
        changed = False
        for pid, (ppid, _, _) in rows.items():
            if ppid in keep and pid not in keep:
                keep.add(pid)
                changed = True
    return [(pid, rows[pid][1], rows[pid][2][:70]) for pid in sorted(keep) if pid in rows]


def main() -> int:
    from app.api import create_app

    print(f"EMBEDDER={os.environ.get('EMBEDDER', 'huggingface (default)')}")
    app = create_app()
    client = app.test_client()
    deadline = time.time() + float(os.environ.get("MEMCHECK_WAIT", "300"))
    while time.time() < deadline:
        body = client.get("/health").get_json()
        if body["components"]["retrieval"]["status"] != "warming" or body["components"]["mcp"]["status"] == "down":
            break
        time.sleep(2)
    print(f"health: {body['status']}  retrieval: {body['components']['retrieval']}")
    resp = client.post("/chat", json={"message": MSG})
    data = resp.get_json()
    print(f"chat: HTTP {resp.status_code}  status={data.get('status')}  source={data.get('meta', {}).get('answer_source')}")

    if body["status"] == "down" or resp.status_code != 200:
        print("NOT MEASURED: the application did not start or the chat failed (see the log lines above).")
        return 2
    rows = tree_rss_mb(os.getpid())
    for pid, mb, cmd in rows:
        print(f"  {mb:7.0f} MB  pid {pid}  {cmd}")
    total = sum(mb for _, mb, _ in rows)
    verdict = "fits" if total < LIMIT_MB * 0.85 else ("tight" if total < LIMIT_MB else "TOO BIG")
    print(f"TOTAL {total:.0f} MB of {LIMIT_MB} MB -> {verdict}")
    return 0 if total < LIMIT_MB else 1


if __name__ == "__main__":
    sys.exit(main())
