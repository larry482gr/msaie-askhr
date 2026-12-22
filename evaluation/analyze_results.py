"""Reproduce the AskHR evaluation summary using Python's standard library."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median


DATE = "2026-12-22"
RUN_IDS = {f"{DATE}-fallback", f"{DATE}-functional-batch"}
METRICS = {
    "groundedness": "Groundedness",
    "citation_accuracy": "Citation accuracy and completeness",
    "tool_selection": "Tool selection",
    "workflow_completion": "Workflow completion",
    "clarification_escalation": "Clarification and escalation",
    "action_safety": "Action safety",
}


def trace_ms(row):
    """Extract only explicit numeric workflow trace timings from notes."""
    match = re.search(r"workflow trace\s*:?\s*(\d+)\s*ms\b",
                      row.get("notes", ""), re.IGNORECASE)
    return int(match.group(1)) if match else None


def answer_mode(row):
    """Use the recorded answer mode, without assuming an LLM failure."""
    notes = row.get("notes", "").lower()
    match = re.search(r"answer wording:\s*(llm|template|deterministic|retrieval_only|unverified)\b", notes)
    if match:
        return match.group(1)
    if "template response" in notes:
        return "template"
    if "deterministic response" in notes:
        return "deterministic"
    return "unverified"


def score_values(rows, column):
    """Ignore explicitly missing or non-applicable values; validate scores."""
    values = []
    for row in rows:
        raw = (row.get(column) or "").strip()
        if raw.upper() in {"", "N/A", "NA"}:
            continue
        value = float(raw)
        if value not in (0, 0.5, 1):
            raise ValueError(f"Unexpected score for {row['test_id']}/{column}: {raw}")
        values.append(value)
    return values


def p95(values):
    """95th percentile with linear interpolation (inclusive endpoints)."""
    ordered = sorted(values)
    position = 0.95 * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def seconds(ms):
    return f"{ms / 1000:.2f} s"


def percent(n, total):
    return f"{100 * n / total:.1f}%" if total else "N/A"


def timing_section(lines, title, rows, extractor):
    values = [v for row in rows if (v := extractor(row)) is not None]
    lines.extend([f"### {title}", "", f"Verified measurements: {len(values)}/{len(rows)}.", ""])
    if values:
        lines.extend([
            "| Statistic | Value |", "|---|---:|",
            f"| Mean | {seconds(mean(values))} |",
            f"| Median | {seconds(median(values))} |",
            f"| Minimum | {seconds(min(values))} |",
            f"| Maximum | {seconds(max(values))} |",
            f"| P95 (linear interpolation) | {seconds(p95(values))} |", "",
        ])
    else:
        lines.extend(["No numeric measurements available.", ""])


def main():
    # Resolve paths relative to the script, not the terminal's working directory.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("evaluation_results.csv"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name(f"quantitative_evaluation_{DATE}.md"))
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"test_id", "run_id", "status", "attempt", "notes", "latency_ms", *METRICS}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing CSV columns: {sorted(missing)}")
        all_rows = list(reader)

    # Restrict this dated report to its two existing evaluation batches.
    executed = [r for r in all_rows if r["status"].strip().upper() not in {"", "NOT_RUN"}]
    batch = [r for r in executed if r["run_id"] in RUN_IDS]
    if not batch:
        raise ValueError("No December 22 evaluation records found.")
    formal = [r for r in batch if not r["status"].strip().upper().startswith("EXPLORATORY")]
    if not formal:
        raise ValueError("No non-exploratory records found.")
    # Never silently count multiple formal attempts as distinct scenarios.
    duplicate_ids = [k for k, n in Counter(r["test_id"] for r in formal).items() if n > 1]
    if duplicate_ids:
        raise ValueError(f"Multiple non-exploratory attempts require review: {duplicate_ids}")

    unique = {r["test_id"] for r in batch}
    statuses = Counter(r["status"].strip().upper() for r in formal)
    modes = Counter(answer_mode(r) for r in batch)
    lines = [
        f"# AskHR quantitative evaluation - {DATE}", "",
        "Preliminary human-reviewed results; not final formal acceptance.",
        "Scope: December 22 fallback and functional-batch runs only.",
        "Exploratory attempts are included in coverage and mode counts, but excluded from quality, formal outcomes and primary timing statistics.",
        "Recorded wording modes do not establish an LLM success rate.", "",
        "## Coverage and outcomes", "",
        f"- All executed records in input CSV (all dates): {len(executed)}",
        f"- Executions in this batch: {len(batch)}",
        f"- Distinct scenarios observed: {len(unique)}",
        f"- Non-exploratory records: {len(formal)}",
        f"- Exploratory records: {len(batch) - len(formal)}", "",
        "| Status | Count | Share of non-exploratory records |", "|---|---:|---:|",
    ]
    for name in ("PASS", "PROVISIONAL_PASS", "PARTIAL", "FAIL"):
        lines.append(f"| {name} | {statuses[name]} | {percent(statuses[name], len(formal))} |")
    for name in sorted(set(statuses) - {"PASS", "PROVISIONAL_PASS", "PARTIAL", "FAIL"}):
        lines.append(f"| {name} | {statuses[name]} | {percent(statuses[name], len(formal))} |")

    lines.extend(["", "## Quality scores", "",
                  "Normalized mean of recorded scores (0, 0.5, 1); missing and N/A excluded per metric.", "",
                  "| Metric | Applicable records | Score |", "|---|---:|---:|"])
    for column, label in METRICS.items():
        values = score_values(formal, column)
        lines.append(f"| {label} | {len(values)} | {percent(sum(values), len(values))} |")

    lines.extend(["", "## Recorded answer wording", "",
                  "| Mode | Executions | Share |", "|---|---:|---:|"])
    for mode in ("llm", "template", "deterministic", "retrieval_only", "unverified"):
        lines.append(f"| {mode} | {modes[mode]} | {percent(modes[mode], len(batch))} |")

    lines.extend(["", "## Performance", "",
                  "Workflow trace durations in notes are not independent end-to-end latency.", "",
                  "Small-sample P95 is descriptive, not a production service-level estimate.", ""])
    timing_section(lines, "Workflow trace duration", formal, trace_ms)

    def recorded_latency(row):
        raw = (row.get("latency_ms") or "").strip()
        if raw.upper() in {"", "N/A", "NA"}:
            return None
        value = float(raw)
        if value < 0:
            raise ValueError(f"Negative latency for {row['test_id']}")
        return value

    timing_section(lines, "Recorded latency (separate CSV field)", formal, recorded_latency)
    lines.extend(["### Trace duration by recorded answer mode", "",
                  "Different workflow complexities prevent direct causal comparison.", "",
                  "| Mode | Measured / applicable | Mean trace duration |", "|---|---:|---:|"])
    for mode in ("llm", "template", "deterministic", "retrieval_only", "unverified"):
        subset = [r for r in formal if answer_mode(r) == mode]
        values = [v for r in subset if (v := trace_ms(r)) is not None]
        avg = seconds(mean(values)) if values else "N/A"
        lines.append(f"| {mode} | {len(values)}/{len(subset)} | {avg} |")

    lines.extend(["", "## Missing workflow trace measurements", ""])
    lines.extend(f"- {r['test_id']} (attempt {r['attempt']})" for r in batch if trace_ms(r) is None)
    lines.extend(["", "## Limitations", "",
                  "- Provisional passes and partial passes are not counted as full passes.",
                  "- Variations in submitted questions and outstanding gold-standard criteria require final review.",
                  "- Model, deployed commit and retrieval configuration were not independently verified for this batch.",
                  "- This report uses reviewer-assigned scores and notes, not an independent audit.",
                  "- No missing timing is estimated or written back to the input CSV.", ""])

    # This creates a derived Markdown report; it never modifies the input CSV.
    if args.output.resolve() == args.csv.resolve():
        raise ValueError("Output must not overwrite the input CSV.")
    report = "\n".join(lines)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    print(f"Report saved: {args.output}")


if __name__ == "__main__":
    main()
