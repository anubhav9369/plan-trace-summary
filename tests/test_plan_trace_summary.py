#!/usr/bin/env python3
"""Tests for plan_trace_summary.py (stdlib unittest)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plan_trace_summary as pts

MODULE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "plan_trace_summary.py")

CLEAN = """\
{"step_id": "s1", "ts": "2026-12-01T09:00:00Z", "modality": "text", "kind": "fetch", "ref": "logs/a.log", "note": ""}
{"step_id": "s1", "ts": "2026-12-01T09:01:00Z", "modality": "image", "kind": "screenshot", "ref": "shots/a.png", "note": ""}
{"step_id": "s2", "ts": "2026-12-01T09:02:00Z", "modality": "text", "kind": "approve", "ref": "logs/b.log", "note": ""}
{"step_id": "s2", "ts": "2026-12-01T09:03:00Z", "modality": "audio", "kind": "send", "ref": "audio/c.m4a", "note": ""}
"""

GAPPY = """\
{"step_id": "s1", "ts": "2026-12-01T09:00:00Z", "modality": "text", "kind": "fetch", "ref": "", "note": ""}
{"step_id": "s2", "ts": "2026-12-01T09:01:00Z", "modality": "text", "kind": "send", "ref": "logs/b.log", "note": ""}
"""


def load(text):
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        f.write(text)
        path = f.name
    try:
        return pts.load_trace(path)
    finally:
        os.unlink(path)


class TestLoad(unittest.TestCase):
    def test_counts_steps_and_events(self):
        events = load(CLEAN)
        self.assertEqual(len(events), 4)
        self.assertEqual(len({e["step_id"] for e in events}), 2)

    def test_bad_json_is_invalid(self):
        with self.assertRaises(ValueError):
            load('{"step_id": "s1", broken\n')

    def test_missing_field_is_invalid(self):
        with self.assertRaises(ValueError):
            load('{"step_id": "s1", "ts": "2026-12-01T09:00:00Z", "modality": "text"}\n')

    def test_unparseable_ts_is_invalid(self):
        with self.assertRaises(ValueError):
            load('{"step_id": "s1", "ts": "yesterday", "modality": "text", "kind": "fetch"}\n')

    def test_empty_trace_is_invalid(self):
        with self.assertRaises(ValueError):
            load("")


class TestSummarise(unittest.TestCase):
    def test_totals_and_span(self):
        s = pts.summarise(load(CLEAN))
        self.assertEqual((s["steps"], s["events"]), (2, 4))
        self.assertEqual(s["span_seconds"], 180.0)
        self.assertEqual(s["modalities"], ["audio", "image", "text"])

    def test_per_step_rows(self):
        s = pts.summarise(load(CLEAN))
        s1 = s["per_step"][0]
        self.assertEqual((s1["step_id"], s1["events"]), ("s1", 2))
        self.assertEqual(s1["modalities"], ["image", "text"])
        self.assertEqual(s1["duration_seconds"], 60.0)
        self.assertEqual(s["per_step"][1]["decisions"], ["approve"])

    def test_clean_trace_is_complete(self):
        s = pts.summarise(load(CLEAN))
        self.assertEqual(s["verdict"], "COMPLETE")
        self.assertEqual(s["gaps"], [])

    def test_missing_ref_gap(self):
        s = pts.summarise(load(GAPPY))
        self.assertEqual(s["verdict"], "GAPS")
        self.assertTrue(any(g["type"] == "missing-evidence-ref"
                            and g["step_id"] == "s1" for g in s["gaps"]))

    def test_single_modality_irreversible_gap(self):
        s = pts.summarise(load(GAPPY))
        self.assertTrue(any(g["type"] == "single-modality-irreversible"
                            and g["step_id"] == "s2" for g in s["gaps"]))

    def test_markdown_contains_verdict_and_steps(self):
        s = pts.summarise(load(CLEAN))
        md = pts.render_markdown(s)
        self.assertIn("**Verdict: COMPLETE**", md)
        self.assertIn("| s1 | 2 |", md)
        self.assertIn("None — every event has an evidence ref", md)


class TestCLI(unittest.TestCase):
    def run_cli(self, text, extra=()):
        with tempfile.TemporaryDirectory() as d:
            trace = os.path.join(d, "trace.jsonl")
            with open(trace, "w") as f:
                f.write(text)
            out = subprocess.run([sys.executable, MODULE, trace, *extra],
                                 capture_output=True, text=True, cwd=d)
            return out, d

    def test_cli_complete_exit_0_and_json_output(self):
        with tempfile.TemporaryDirectory() as d:
            trace = os.path.join(d, "trace.jsonl")
            with open(trace, "w") as f:
                f.write(CLEAN)
            summary = os.path.join(d, "summary.json")
            out = subprocess.run([sys.executable, MODULE, trace, "--json", summary],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0)
            self.assertIn("COMPLETE", out.stdout)
            with open(summary) as f:
                data = json.load(f)
            self.assertEqual(data["verdict"], "COMPLETE")
            self.assertEqual(data["steps"], 2)


if __name__ == "__main__":
    unittest.main()
