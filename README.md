# Tiny Log Stats

Log-file statistics in pure Python — standard library only.
Two implementations of the same core job:

- a **readable reference** (`log_stats.py`) that parses plain-text and
  JSON-lines logs and reports counts per level, counts per hour, top
  messages, error rate, and the covered time range;
- a **code-golfed version** (`golf.py`, **70 bytes**) that computes
  per-level counts from stdin, proven equivalent to the reference on
  plain-format input by the test suite.

```python
from collections import*
print(Counter(l.split()[2]for l in open(0)))
```

## Usage

```bash
# File argument, or stdin when omitted / '-'
python3 log_stats.py app.log
tail -n 10000 app.log | python3 log_stats.py

# More top messages, or JSON output for scripting
python3 log_stats.py app.log --top 10
python3 log_stats.py app.log --json

# The golf version (plain format only)
python3 golf.py < app.log
```

As a library:

```python
from log_stats import collect, format_report

stats = collect(open("app.log"))
print(stats.levels)      # Counter({'INFO': 3, 'ERROR': 2, ...})
print(stats.error_rate)  # 0.4286
print(format_report(stats, top=3))
```

## Input formats

Plain text, with a space or `T` separator, optional fractional seconds,
and an optional bracketed level:

```
2026-12-12 10:00:00 INFO request ok
2026-12-12T10:00:00.123 [WARNING] slow query
```

JSON lines, with flexible key names (`timestamp`/`time`/`ts`,
`level`/`severity`, `message`/`msg`):

```
{"timestamp": "2026-12-12T10:00:00", "level": "INFO", "message": "request ok"}
```

Levels are upper-cased and aliases normalized (`WARN` → `WARNING`,
`ERR` → `ERROR`, `FATAL` → `CRITICAL`). Lines matching neither format
are counted as unparsed and reported, never silently dropped. Blank
lines are ignored. Aggregation is streaming: memory grows with the
number of distinct hours and messages, not with the line count.

Error rate is the share of parsed lines at `ERROR` or `CRITICAL`.

## Example

Input: 6 plain lines, 1 JSON line, 1 garbage line. Real output of
`python3 log_stats.py --top 3`:

```
lines: 8 (parsed 7, unparsed 1)
range: 2026-12-12 09:15:01 .. 2026-12-12 11:00:00
error rate: 42.86%
levels:
  INFO      3
  WARNING   1
  ERROR     2
  CRITICAL  1
per hour:
  2026-12-12 09:00  2
  2026-12-12 10:00  4
  2026-12-12 11:00  1
top messages (max 3):
       2  request ok
       2  disk full
       1  server started
```

## Benchmark

`benchmark.py` generates a deterministic 500,000-line log (90% plain,
10% JSON, seed 42) and times the full parse-and-aggregate pass.
Measured on the development VM, two consecutive runs:

```
lines: 500000 (parsed 500000, unparsed 0)
elapsed: 3.25 s
throughput: 153,883 lines/s
error rate: 7.00%
```

The second run measured 153,226 lines/s, so ~153k lines/s is the
honest figure for this machine. The regex + `datetime.fromisoformat`
parse dominates; this is a small stats tool, not a log pipeline.

## Tests

```bash
python3 test_log_stats.py
```

17 tests: plain/JSON parsing (separators, brackets, aliases, alternate
keys, unparsed lines), aggregation (levels, hours, top messages, error
rate, time range, empty and mixed input), the CLI over stdin in text
and JSON modes, and golf-vs-reference equivalence on plain-format
input. Note the golf version assumes every line is plain format with a
canonical level as the third token — that assumption is exactly what
buys its 70 bytes.

## License

MIT — see `LICENSE`.
