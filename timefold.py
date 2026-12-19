import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys


HEADER = ["timestamp", "source", "event"]
STAMP = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]{1,9}))?(Z|[+-][0-9]{2}:[0-9]{2})"
)


def utc_timestamp(value):
    match = STAMP.fullmatch(value)
    if not match:
        raise ValueError("expected YYYY-MM-DDTHH:MM:SS[.fraction] with Z or ±HH:MM")
    year, month, day, hour, minute, second, fraction, offset = match.groups()
    delta = timedelta()
    if offset != "Z":
        if offset == "-00:00":
            raise ValueError("-00:00 is not an explicit local offset")
        hours, minutes = int(offset[1:3]), int(offset[4:])
        if hours > 23 or minutes > 59:
            raise ValueError("offset out of range")
        delta = timedelta(hours=hours, minutes=minutes)
        if offset.startswith("-"):
            delta = -delta
    try:
        stamp = datetime(
            *map(int, (year, month, day, hour, minute, second)),
            tzinfo=timezone(delta),
        ).astimezone(timezone.utc)
    except (OverflowError, ValueError) as exc:
        raise ValueError("invalid date, time or UTC result") from exc
    return stamp.isoformat(timespec="seconds")[:-6] + "." + (fraction or "").ljust(9, "0") + "Z"


def read_events(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file, strict=True)
        line = 1
        try:
            if next(rows, None) != HEADER:
                raise ValueError("expected CSV header: " + ",".join(HEADER))
            while True:
                line = rows.line_num + 1
                row = next(rows, None)
                if row is None:
                    break
                if len(row) != len(HEADER):
                    raise ValueError("expected exactly three columns")
                original, source, event = row
                if not source.strip() or not event.strip():
                    raise ValueError("source and event must not be empty")
                if any("\0" in field for field in row):
                    raise ValueError("NUL byte in record")
                yield {
                    "utc": utc_timestamp(original),
                    "original_timestamp": original,
                    "source": source,
                    "event": event,
                    "file": path.name,
                    "line": line,
                }
        except (csv.Error, ValueError) as exc:
            if isinstance(exc, UnicodeError):
                raise ValueError(f"{path}: invalid UTF-8 input") from exc
            raise ValueError(f"{path}:{line}: {exc}") from exc


def merge(paths):
    names = set()
    events = []
    for path in paths:
        if path.name in names:
            raise ValueError(f"duplicate input basename: {path.name}")
        names.add(path.name)
        events.extend(read_events(path))
    events.sort(key=lambda row: (row["utc"], row["file"], row["line"]))
    return events


def main():
    parser = argparse.ArgumentParser(description="Merge CSV timelines into UTC-sorted JSONL")
    parser.add_argument("csv", metavar="CSV", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        events = merge(args.csv)
    except (OSError, ValueError) as exc:
        print(f"timefold: {exc}", file=sys.stderr)
        return 1
    for row in events:
        print(json.dumps(row, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
