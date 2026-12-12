#!/usr/bin/env python3
"""Tiny log-file statistics: counts per level and hour, top messages,
error rate, and time range. Pure Python, standard library only.

Two line formats are understood:

  plain   2026-12-12 10:00:00 INFO message text
          2026-12-12T10:00:00 [WARNING] message text
  JSON    {"timestamp": "2026-12-12T10:00:00", "level": "INFO",
           "message": "message text"}

JSON keys are flexible: timestamp/time/ts, level/severity,
message/msg. Lines matching neither format are counted as unparsed,
never silently dropped.
"""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

LEVELS = ("TRACE", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
_ALIASES = {"WARN": "WARNING", "ERR": "ERROR", "FATAL": "CRITICAL"}

_PLAIN = re.compile(
    r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:[.,]\d+)?\s+"
    r"\[?([A-Za-z]+)\]?\s*:?\s*(.*)$"
)


@dataclass
class Record:
    when: datetime
    level: str
    message: str


def normalize_level(raw):
    level = str(raw).strip().upper()
    return _ALIASES.get(level, level)


def _parse_time(text):
    text = str(text).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def parse_line(line):
    """Parse one log line into a Record, or return None if unrecognized."""
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except ValueError:
            return None
        if not isinstance(obj, dict):
            return None
        when = _parse_time(
            obj.get("timestamp", obj.get("time", obj.get("ts", "")))
        )
        level = obj.get("level", obj.get("severity"))
        message = obj.get("message", obj.get("msg", ""))
        if when is None or level is None:
            return None
        return Record(when, normalize_level(level), str(message))
    match = _PLAIN.match(line)
    if not match:
        return None
    date, clock, level, message = match.groups()
    when = _parse_time(f"{date}T{clock}")
    if when is None:
        return None
    return Record(when, normalize_level(level), message.strip())


@dataclass
class Stats:
    total: int = 0
    unparsed: int = 0
    levels: Counter = field(default_factory=Counter)
    hours: Counter = field(default_factory=Counter)
    messages: Counter = field(default_factory=Counter)
    first: datetime = None
    last: datetime = None

    @property
    def parsed(self):
        return self.total - self.unparsed

    @property
    def error_rate(self):
        """Share of parsed lines at ERROR or CRITICAL, 0.0-1.0."""
        if not self.parsed:
            return 0.0
        errors = self.levels["ERROR"] + self.levels["CRITICAL"]
        return errors / self.parsed


def collect(lines):
    """Aggregate an iterable of raw log lines into a Stats object.

    Streaming: memory grows with distinct hours/messages, not line count.
    """
    stats = Stats()
    for line in lines:
        if not line.strip():
            continue
        stats.total += 1
        record = parse_line(line)
        if record is None:
            stats.unparsed += 1
            continue
        stats.levels[record.level] += 1
        stats.hours[record.when.strftime("%Y-%m-%d %H:00")] += 1
        stats.messages[record.message] += 1
        if stats.first is None or record.when < stats.first:
            stats.first = record.when
        if stats.last is None or record.when > stats.last:
            stats.last = record.when
    return stats


def format_report(stats, top=5):
    out = []
    out.append(f"lines: {stats.total} "
               f"(parsed {stats.parsed}, unparsed {stats.unparsed})")
    if stats.first is not None:
        out.append(f"range: {stats.first:%Y-%m-%d %H:%M:%S} .. "
                   f"{stats.last:%Y-%m-%d %H:%M:%S}")
    out.append(f"error rate: {stats.error_rate:.2%}")
    out.append("levels:")
    ordered = [lv for lv in LEVELS if lv in stats.levels]
    ordered += sorted(set(stats.levels) - set(LEVELS))
    for level in ordered:
        out.append(f"  {level:<9} {stats.levels[level]}")
    out.append("per hour:")
    for hour in sorted(stats.hours):
        out.append(f"  {hour}  {stats.hours[hour]}")
    out.append(f"top messages (max {top}):")
    for message, count in stats.messages.most_common(top):
        out.append(f"  {count:>6}  {message}")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Statistics for plain-text and JSON-lines log files.")
    parser.add_argument("file", nargs="?",
                        help="log file to read (default: stdin; '-' = stdin)")
    parser.add_argument("--top", type=int, default=5,
                        help="how many top messages to show (default 5)")
    parser.add_argument("--json", action="store_true",
                        help="emit the report as JSON instead of text")
    args = parser.parse_args(argv)

    if args.file and args.file != "-":
        with open(args.file, encoding="utf-8", errors="replace") as handle:
            stats = collect(handle)
    else:
        stats = collect(sys.stdin)

    if args.json:
        print(json.dumps({
            "total": stats.total,
            "parsed": stats.parsed,
            "unparsed": stats.unparsed,
            "error_rate": round(stats.error_rate, 6),
            "first": stats.first.isoformat() if stats.first else None,
            "last": stats.last.isoformat() if stats.last else None,
            "levels": dict(stats.levels),
            "hours": dict(sorted(stats.hours.items())),
            "top_messages": stats.messages.most_common(args.top),
        }, indent=2))
    else:
        print(format_report(stats, top=args.top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
