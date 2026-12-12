#!/usr/bin/env python3
"""Tests for log_stats and golf.py. Run directly: python3 test_log_stats.py"""

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

from log_stats import collect, format_report, parse_line

HERE = Path(__file__).parent

SAMPLE = [
    "2026-12-12 09:15:01 INFO server started",
    "2026-12-12 09:15:02 DEBUG cache warm",
    "2026-12-12 09:41:10 INFO request ok",
    "2026-12-12 10:02:33 WARN slow query",
    "2026-12-12 10:05:00 ERROR disk full",
    "2026-12-12 10:05:01 ERROR disk full",
    "2026-12-12 10:07:44 INFO request ok",
    "2026-12-12 11:00:00 CRITICAL database down",
    "this line is not a log line",
    "",
]


class ParseTests(unittest.TestCase):
    def test_plain(self):
        rec = parse_line("2026-12-12 10:00:00 INFO hello world")
        self.assertEqual(rec.level, "INFO")
        self.assertEqual(rec.message, "hello world")
        self.assertEqual(rec.when.hour, 10)

    def test_plain_t_separator_and_brackets(self):
        rec = parse_line("2026-12-12T10:00:00 [warning] careful: now")
        self.assertEqual(rec.level, "WARNING")
        self.assertEqual(rec.message, "careful: now")

    def test_plain_milliseconds_and_alias(self):
        rec = parse_line("2026-12-12 10:00:00.123 ERR boom")
        self.assertEqual(rec.level, "ERROR")
        self.assertEqual(rec.message, "boom")

    def test_json(self):
        line = json.dumps({"timestamp": "2026-12-12T10:00:00",
                           "level": "error", "message": "bad thing"})
        rec = parse_line(line)
        self.assertEqual(rec.level, "ERROR")
        self.assertEqual(rec.message, "bad thing")

    def test_json_alternate_keys(self):
        line = json.dumps({"ts": "2026-12-12 10:00:00",
                           "severity": "WARN", "msg": "heads up"})
        rec = parse_line(line)
        self.assertEqual(rec.level, "WARNING")
        self.assertEqual(rec.message, "heads up")

    def test_unparsed(self):
        self.assertIsNone(parse_line("just some text"))
        self.assertIsNone(parse_line("{not json"))
        self.assertIsNone(parse_line(""))
        self.assertIsNone(parse_line('{"level": "INFO"}'))


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.stats = collect(SAMPLE)

    def test_counts(self):
        self.assertEqual(self.stats.total, 9)
        self.assertEqual(self.stats.parsed, 8)
        self.assertEqual(self.stats.unparsed, 1)

    def test_levels_with_alias(self):
        self.assertEqual(dict(self.stats.levels),
                         {"INFO": 3, "DEBUG": 1, "WARNING": 1,
                          "ERROR": 2, "CRITICAL": 1})

    def test_hours(self):
        self.assertEqual(dict(self.stats.hours),
                         {"2026-12-12 09:00": 3, "2026-12-12 10:00": 4,
                          "2026-12-12 11:00": 1})

    def test_top_messages(self):
        top = self.stats.messages.most_common(2)
        self.assertEqual(top, [("request ok", 2), ("disk full", 2)])

    def test_error_rate(self):
        self.assertAlmostEqual(self.stats.error_rate, 3 / 8)

    def test_time_range(self):
        self.assertEqual(self.stats.first.strftime("%H:%M:%S"), "09:15:01")
        self.assertEqual(self.stats.last.strftime("%H:%M:%S"), "11:00:00")

    def test_empty(self):
        stats = collect([])
        self.assertEqual(stats.total, 0)
        self.assertEqual(stats.error_rate, 0.0)
        self.assertIn("lines: 0", format_report(stats))

    def test_mixed_formats(self):
        lines = SAMPLE[:2] + [json.dumps(
            {"timestamp": "2026-12-12T12:00:00", "level": "INFO",
             "message": "json line"})]
        stats = collect(lines)
        self.assertEqual(stats.levels["INFO"], 2)
        self.assertEqual(stats.hours["2026-12-12 12:00"], 1)


class CliTests(unittest.TestCase):
    def run_cli(self, args, stdin):
        return subprocess.run(
            [sys.executable, str(HERE / "log_stats.py"), *args],
            input=stdin, capture_output=True, text=True, check=True)

    def test_cli_stdin(self):
        out = self.run_cli([], "\n".join(SAMPLE)).stdout
        self.assertIn("lines: 9 (parsed 8, unparsed 1)", out)
        self.assertIn("error rate: 37.50%", out)

    def test_cli_json(self):
        out = self.run_cli(["--json", "--top", "1"], "\n".join(SAMPLE)).stdout
        data = json.loads(out)
        self.assertEqual(data["levels"]["ERROR"], 2)
        self.assertEqual(data["top_messages"], [["request ok", 2]])


class GolfTests(unittest.TestCase):
    def test_golf_matches_reference_on_plain_sample(self):
        # golf.py assumes every line is plain format with the level as the
        # third whitespace-separated token, so feed it only such lines
        # (canonical level names, no aliases).
        lines = [l for l in SAMPLE
                 if parse_line(l) and "WARN " not in l]
        proc = subprocess.run(
            [sys.executable, str(HERE / "golf.py")],
            input="\n".join(lines), capture_output=True, text=True,
            check=True)
        golf_counts = ast.literal_eval(
            proc.stdout.strip().removeprefix("Counter(").removesuffix(")"))
        reference = collect(lines)
        self.assertEqual(golf_counts, dict(reference.levels))


if __name__ == "__main__":
    unittest.main(verbosity=2)
