#!/usr/bin/env python3
"""Summarise an approval trace into a one-page sign-off report.

Reads a trace (trace.jsonl, one JSON event per line: step_id, ts,
modality, kind, ref, note — the same format plan-trace-replay reads)
and reports, for a human about to sign off on a plan run:

- totals: steps, events, wall-clock span, modalities and kinds seen
- per step: event count, modalities, kinds, first/last timestamp,
  duration, and any decision events (approve / reject / refine)
- gaps worth seeing before sign-off:
  - an event with no evidence ref (nothing to check it against)
  - an irreversible step (any event with kind "send") proven by a
    single modality only — the two-modality rule from
    plan-multimodal-trace

Verdict: COMPLETE when there are no gaps, GAPS otherwise.

Usage:
    python3 plan_trace_summary.py trace.jsonl [--md summary.md] [--json summary.json]

Exit codes: 0 = COMPLETE; 1 = GAPS; 3 = INVALID input
(bad JSON, missing file, missing fields, unparseable timestamp).
Stdlib only.
"""
import argparse
import json
import sys
from datetime import datetime, timezone

REQUIRED_FIELDS = ("step_id", "ts", "modality", "kind")
DECISION_KINDS = ("approve", "reject", "refine")
IRREVERSIBLE_KINDS = ("send",)


def parse_ts(value, lineno):
    """Parse an ISO-8601 timestamp; raise ValueError with context."""
    try:
        ts = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"line {lineno}: unparseable ts {value!r}")
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def load_trace(path):
    """Load a trace.jsonl file. Returns a list of events in file order.

    Raises ValueError on any malformed line; FileNotFoundError when the
    file does not exist.
    """
    events = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}")
            if not isinstance(event, dict):
                raise ValueError(f"line {lineno}: event is not a JSON object")
            for field in REQUIRED_FIELDS:
                if field not in event or event[field] in (None, ""):
                    raise ValueError(f"line {lineno}: missing field {field!r}")
            event = dict(event)
            event["ts"] = parse_ts(event["ts"], lineno)
            event.setdefault("ref", "")
            event.setdefault("note", "")
            events.append(event)
    if not events:
        raise ValueError("trace is empty")
    return events


def summarise(events):
    """Build the summary dict for a list of loaded events."""
    steps = {}
    order = []
    for event in events:
        step_id = event["step_id"]
        if step_id not in steps:
            steps[step_id] = []
            order.append(step_id)
        steps[step_id].append(event)

    first_ts = min(e["ts"] for e in events)
    last_ts = max(e["ts"] for e in events)
    kind_counts = {}
    for event in events:
        kind_counts[event["kind"]] = kind_counts.get(event["kind"], 0) + 1

    step_rows = []
    gaps = []
    for step_id in order:
        step_events = steps[step_id]
        modalities = sorted({e["modality"] for e in step_events})
        kinds = sorted({e["kind"] for e in step_events})
        step_first = min(e["ts"] for e in step_events)
        step_last = max(e["ts"] for e in step_events)
        decisions = [e["kind"] for e in step_events if e["kind"] in DECISION_KINDS]
        missing_refs = [e for e in step_events if not e.get("ref")]
        step_rows.append({
            "step_id": step_id,
            "events": len(step_events),
            "modalities": modalities,
            "kinds": kinds,
            "first_ts": step_first.isoformat().replace("+00:00", "Z"),
            "last_ts": step_last.isoformat().replace("+00:00", "Z"),
            "duration_seconds": (step_last - step_first).total_seconds(),
            "decisions": decisions,
            "missing_refs": len(missing_refs),
        })
        if missing_refs:
            gaps.append({
                "step_id": step_id,
                "type": "missing-evidence-ref",
                "detail": f"{len(missing_refs)} event(s) with no evidence ref",
            })
        irreversible = any(e["kind"] in IRREVERSIBLE_KINDS for e in step_events)
        if irreversible and len(modalities) < 2:
            gaps.append({
                "step_id": step_id,
                "type": "single-modality-irreversible",
                "detail": f"irreversible step proven by {modalities} only",
            })

    return {
        "steps": len(order),
        "events": len(events),
        "first_ts": first_ts.isoformat().replace("+00:00", "Z"),
        "last_ts": last_ts.isoformat().replace("+00:00", "Z"),
        "span_seconds": (last_ts - first_ts).total_seconds(),
        "modalities": sorted({e["modality"] for e in events}),
        "kind_counts": dict(sorted(kind_counts.items())),
        "decisions": sum(1 for e in events if e["kind"] in DECISION_KINDS),
        "per_step": step_rows,
        "gaps": gaps,
        "verdict": "GAPS" if gaps else "COMPLETE",
    }


def render_markdown(summary):
    """Render the summary as a one-page Markdown report."""
    lines = ["# Trace summary", ""]
    lines.append(f"**Verdict: {summary['verdict']}**")
    lines.append("")
    lines.append(f"- Steps: {summary['steps']}")
    lines.append(f"- Events: {summary['events']}")
    lines.append(f"- Span: {summary['first_ts']} → {summary['last_ts']} "
                 f"({summary['span_seconds']:.0f}s)")
    lines.append(f"- Modalities: {', '.join(summary['modalities'])}")
    lines.append("- Kinds: " + ", ".join(
        f"{kind} ×{count}" for kind, count in summary["kind_counts"].items()))
    lines.append(f"- Decision events: {summary['decisions']}")
    lines.append("")
    lines.append("## Per step")
    lines.append("")
    lines.append("| Step | Events | Modalities | Kinds | Duration | Decisions | Missing refs |")
    lines.append("| --- | ---: | --- | --- | ---: | ---: | ---: |")
    for row in summary["per_step"]:
        lines.append(
            f"| {row['step_id']} | {row['events']} | "
            f"{', '.join(row['modalities'])} | {', '.join(row['kinds'])} | "
            f"{row['duration_seconds']:.0f}s | "
            f"{', '.join(row['decisions']) or '—'} | {row['missing_refs']} |")
    lines.append("")
    lines.append("## Gaps")
    lines.append("")
    if not summary["gaps"]:
        lines.append("None — every event has an evidence ref, and every "
                     "irreversible step has two-modality proof.")
    else:
        for gap in summary["gaps"]:
            lines.append(f"- **{gap['step_id']}** ({gap['type']}): {gap['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Summarise an approval trace into a sign-off report.")
    parser.add_argument("trace", help="trace.jsonl file to summarise")
    parser.add_argument("--md", dest="md", help="write Markdown report to this file")
    parser.add_argument("--json", dest="json", help="write JSON summary to this file")
    args = parser.parse_args(argv)

    try:
        events = load_trace(args.trace)
    except FileNotFoundError:
        print(f"error: no such file: {args.trace}", file=sys.stderr)
        return 3
    except ValueError as exc:
        print(f"error: invalid trace: {exc}", file=sys.stderr)
        return 3

    summary = summarise(events)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as f:
            f.write(render_markdown(summary))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
            f.write("\n")
    print(f"{summary['verdict']}: {summary['events']} events, "
          f"{summary['steps']} steps, {len(summary['gaps'])} gap(s), "
          f"span {summary['span_seconds']:.0f}s")
    return 0 if summary["verdict"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
