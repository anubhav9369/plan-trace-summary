# plan-trace-summary

Summarise an approval trace into a one-page sign-off report.

Before a human signs off on a plan run, they want the whole run on
one page: what happened, how long it took, what was decided, and —
most importantly — what is missing. This tool reads a trace (the
`trace.jsonl` format from
[plan-trace-replay](https://github.com/anubhav9369/plan-trace-replay):
one JSON event per line with `step_id`, `ts`, `modality`, `kind`,
`ref`, `note`) and reports:

- totals: steps, events, wall-clock span, modalities and kinds seen
- per step: event count, modalities, kinds, first/last timestamp,
  duration, and any decision events (approve / reject / refine)
- gaps worth seeing before sign-off:
  - an event with no evidence ref — nothing to check it against
  - an irreversible step (any event with kind `send`) proven by a
    single modality only — the two-modality rule from
    [plan-multimodal-trace](https://github.com/anubhav9369/plan-multimodal-trace)
- a verdict: `COMPLETE` when there are no gaps, `GAPS` otherwise

Part of the Week 4 multimodal-tracing toolset for
BRJP26100123 — Building Trustworthy AI Systems through Explainability
and Human-in-the-Loop Control (BITS-RMIT).

## Usage

```bash
python3 plan_trace_summary.py trace.jsonl \
    [--md summary.md] [--json summary.json]
```

Exit codes: `0` = COMPLETE, `1` = GAPS, `3` = INVALID input
(bad JSON, missing file, missing fields, unparseable timestamp).
Stdlib only — no dependencies.

## Example

`examples/trace.jsonl` is a four-step reading-group summary run. Its
summary (`examples/summary.md`) catches two real gaps:

- **s3** has a voice-note with no evidence ref — the spoken review
  cannot be checked against a file
- **s4** sent the summary to 14 recipients proven by text alone —
  no second modality for an irreversible step

```bash
python3 plan_trace_summary.py examples/trace.jsonl \
    --md examples/summary.md --json examples/summary.json
# GAPS: 8 events, 4 steps, 2 gap(s), span 480s
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```
