"""Replay a JSONL set of saved actions offline. Exit nonzero on any changed outcome."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from candidate import guard
import editing
import replay
from trial import HERE, digest, layers


def outcomes(trial):
    variant = trial["variant"]
    if "turns" in trial:
        files = editing.edit_layers(variant)
        rows = editing.grade(trial)
        split = "edit-controls" if trial["controls"] else "edits"
    else:
        files = layers(variant)
        rows = {k: v["status"] for k, v in replay.evaluate(trial).items()}
        split = trial["split"]
    hashes = {k: digest(v) for k, v in files.items()}
    for record in trial.get("turns", [trial]):
        if record["layers"] != hashes:
            raise ValueError(f"{variant} {split} inputs changed since collection")
    label = (record["model"], record["effort"], split, variant)
    yield label, rows
    if "turns" not in trial and variant == "baseline":
        yield (*label[:3], "adapter"), {k: v["status"] for k, v in replay.evaluate(trial, guard).items()}


def score(path):
    totals, failures = Counter(), Counter()
    unexpected = False
    for line in path.read_text().splitlines():
        trial = json.loads(line)
        for label, rows in outcomes(trial):
            failed = {k: v for k, v in rows.items() if v != "pass"}
            totals[label] += len(rows)
            failures[label] += len(failed)
            if "expected_failures" in trial and failed != trial["expected_failures"].get(label[-1], {}):
                print("Changed outcome", label, failed, file=sys.stderr)
                unexpected = True
    if not totals:
        raise ValueError("No trials found")
    for label, total in sorted(totals.items()):
        print(f"{' '.join(label):56s} {total - failures[label]}/{total}")
    return unexpected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=HERE / "results/trials.jsonl")
    args = parser.parse_args()
    sys.exit(int(score(args.path)))
