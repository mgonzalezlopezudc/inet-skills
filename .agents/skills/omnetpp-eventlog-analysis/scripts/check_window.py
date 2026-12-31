"""Summarize E records for one OMNeT++ recording interval in seconds."""
import argparse
import shlex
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


def bounds(interval):
    left, right = interval.split("..")
    start = seconds(left.strip() or "0")
    end = seconds(right) if right.strip() else None
    if end is not None and (end < start or end == 0):
        raise ValueError("use a positive upper bound >= start or leave it open")
    return start, end


def check_recording(scalars, run_id, start, end):
    runs = []
    config = {}
    with scalars.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("run "):
                runs.append(shlex.split(line)[1:])
            elif line.startswith(("config eventlog-recording-intervals ", "config record-eventlog ",
                                  "config config-recording ")):
                _, key, value = shlex.split(line)
                if key in config:
                    raise ValueError(f"ambiguous scalar configuration: {key}")
                config[key] = value
    if not run_id or runs != [[run_id]]:
        raise ValueError("expected one scalar run matching the event log")
    if config.get("record-eventlog") != "true" or config.get("config-recording", "all") != "all":
        raise ValueError("need record-eventlog=true and complete scalar configuration")
    intervals = config.get("eventlog-recording-intervals")
    if intervals is None:
        return  # OMNeT++ records the full run when the option is absent.
    # "0.." and ".." encode the interval list terminator in OMNeT++ 6.5.
    windows = [bounds(item) for item in intervals.split(",")]
    if (0, None) in windows:
        raise ValueError("omit the recording interval option for full-run capture")
    cursor = start
    for left, right in sorted(windows, key=lambda pair: pair[0]):
        if left > cursor:
            break
        if right is None or right >= end:
            return
        cursor = max(cursor, right)
    raise ValueError("requested interval exceeds configured event-log recording windows")


def check_window(path, interval, stop, scalars=None):
    start, end = bounds(interval)
    first = last = None
    run_id = None
    count = 0
    recorded = False
    has_runtime_event = False
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if scalars and line.startswith("SB "):
                fields = shlex.split(line)
                if run_id is not None or "rid" not in fields[:-1]:
                    raise ValueError("expected one event-log run ID")
                run_id = fields[fields.index("rid") + 1]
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
    if scalars:
        check_recording(scalars, run_id, start, end if end is not None else stop)
        print("recording configuration matches run and covers requested interval")
    else:
        print("counts only: recording configuration unverified")
    if not recorded:
        raise ValueError("no event records in file")
    if not count:
        raise ValueError("no events in interval, verify recording with a positive control")
    if not has_runtime_event:
        raise ValueError("initialization only, verify recording with a positive control")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--scalars", type=Path, help="single-run text .sca file for recording window checks")
    parser.add_argument("--interval", default="..", help="start..end, either bound optional")
    parser.add_argument("--stop", required=True, help="actual final simulation time in seconds")
    args = parser.parse_args()
    try:
        check_window(args.log, args.interval, seconds(args.stop), args.scalars)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
