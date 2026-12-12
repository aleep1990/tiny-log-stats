#!/usr/bin/env python3
"""Benchmark: generate a deterministic 500k-line log in memory and time
collect() over it. Plain lines dominate; every 10th line is JSON."""

import json
import random
import time

from log_stats import collect

LEVELS = (["INFO"] * 70 + ["DEBUG"] * 15 + ["WARNING"] * 8
          + ["ERROR"] * 6 + ["CRITICAL"] * 1)
MESSAGES = ["request ok", "cache hit", "cache miss", "slow query",
            "disk full", "user login", "job done", "retrying upstream",
            "connection reset", "checkpoint written"]


def generate(count=500_000, seed=42):
    rng = random.Random(seed)
    lines = []
    for i in range(count):
        hour = i * 24 // count
        minute = rng.randrange(60)
        second = rng.randrange(60)
        level = rng.choice(LEVELS)
        message = rng.choice(MESSAGES)
        if i % 10 == 9:
            lines.append(json.dumps({
                "timestamp": f"2026-12-12T{hour:02d}:{minute:02d}:{second:02d}",
                "level": level, "message": message}))
        else:
            lines.append(f"2026-12-12 {hour:02d}:{minute:02d}:{second:02d} "
                         f"{level} {message}")
    return lines


def main():
    lines = generate()
    start = time.perf_counter()
    stats = collect(lines)
    elapsed = time.perf_counter() - start
    print(f"lines: {stats.total} (parsed {stats.parsed}, "
          f"unparsed {stats.unparsed})")
    print(f"elapsed: {elapsed:.2f} s")
    print(f"throughput: {stats.total / elapsed:,.0f} lines/s")
    print(f"error rate: {stats.error_rate:.2%}")


if __name__ == "__main__":
    main()
