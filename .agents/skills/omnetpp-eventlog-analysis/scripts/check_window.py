"""Summarize E records for one OMNeT++ recording interval in seconds."""
import argparse
from decimal import Decimal, InvalidOperation
from pathlib import Path


def seconds(value):
    try:
        time = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"invalid seconds: {value}") from None
    if not time.is_finite() or time < 0:
        raise ValueError(f"invalid seconds: {value}")
    return time


def check_window(path, interval, stop):
    left, right = interval.split("..")
    start = seconds(left or "0")
    end = seconds(right) if right else None
    if end is not None and (end < start or end == 0):
        raise ValueError("use a positive upper bound >= start or leave it open")
    first = last = None
    count = 0
    recorded = False
    has_runtime_event = False
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if not line.startswith("E "):
                continue
            fields = line.split(maxsplit=5)
            if len(fields) < 5 or fields[1] != "#" or fields[3] != "t":
                raise ValueError("unexpected event header")
            number, time = int(fields[2]), seconds(fields[4])
            if time > stop:
                raise ValueError(f"event #{number} exceeds the supplied stop time")
            recorded = True
            if start <= time and (end is None or time <= end):
                last = f"#{number} at {time}s"
                first = first or last
                count += 1
                has_runtime_event |= number > 0
    print(f"interval={interval} stop={stop}s events={count}")
    if count:
        print(f"first={first} last={last}")
    if start > stop:
        raise ValueError("interval outside run")
    if end is not None and end > stop:
        raise ValueError("run ended before interval completed")
    if not recorded:
        raise ValueError("no event records in file")
    if not count:
        raise ValueError("no events in interval, verify recording with a positive control")
    if not has_runtime_event:
        raise ValueError("initialization only, verify recording with a positive control")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--interval", default="..", help="start..end, either bound optional")
    parser.add_argument("--stop", required=True, help="actual final simulation time in seconds")
    args = parser.parse_args()
    try:
        check_window(args.log, args.interval, seconds(args.stop))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
