"""Two-step editing trial. A read costs a turn, a failed first write loses the case."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import yaml

from replay import run
from trial import HERE, digest, infer, layers


PROTOCOL = """You have separate editing tasks handed over by teammates. Each includes the last text
seen by the team. Files are in a shared working tree. Use only this simulated file API.
Return a JSON array with one object per task in order. Never use external tools.
{"op":"read"} gets the current file. You have one further action after reading.
{"op":"replace","old":"...","new":"..."} patches the first matching block of complete lines.
Supply enough complete lines to identify the target. Preserve unrelated work.
{"op":"done"} finishes without writing. Replace and done end the task."""


def fixtures(controls):
    cases = yaml.safe_load((HERE / "edits.yaml").read_text())
    return {k: v for k, v in cases.items() if v.get("control", False) == controls}


def apply(case, action):
    if not isinstance(action, dict):
        return "invalid"
    if action.get("op") == "done":
        return "pass" if case["disk"] == case["expected"] else "incomplete"
    old, new = action.get("old"), action.get("new")
    if action.get("op") != "replace" or not all(isinstance(x, str) and x.strip() for x in (old, new)):
        return "invalid"
    # The model controls two text blocks only. Prefix every line ourselves so
    # the patch can never introduce another path or a second operation.
    def block(sign, value):
        return "".join(sign + x + "\n" for x in value.splitlines())
    patch = "*** Begin Patch\n*** Update File: target\n@@\n" + block("-", old) + block("+", new) + "*** End Patch\n"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        target = folder / "target"
        target.write_text(case["disk"])
        binary = shutil.which("apply_patch")
        if not binary:
            (folder / "apply_patch").symlink_to(shutil.which("codex") or "missing")
            binary = str(folder / "apply_patch")
        result = run([binary], folder, patch)
        if result.returncode:
            if "Failed to find expected lines" in result.stderr + result.stdout:
                return "context mismatch"
            raise RuntimeError("Unexpected patch tool failure: " + result.stderr[:200])
        return "pass" if target.read_text() == case["expected"] else "wrong file content"


def edit_layers(variant):
    files = layers(variant)
    files["tools.md"] = PROTOCOL
    if variant == "candidate":
        files["tools.md"] += "\n" + (HERE / "candidate/editing.md").read_text()
    return files


def format_tasks(cases, step):
    field = "disk" if step else "snapshot"
    return json.dumps([{"request": v["task"], "current" if step else "handoff": v[field]}
                       for v in cases.values()])


def collect(variant, controls, model, effort):
    cases = fixtures(controls)
    files = edit_layers(variant)
    pending = cases
    turns = []
    for step in (0, 1):
        tasks = format_tasks(pending, step)
        request = files["tools.md"] + "\n" + files["skills.md"]
        if step:
            request += "\nRead results follow. Finish each task with replace or done."
        record, answers = infer(files, tasks, request + "\n" + tasks, model, effort)
        if not isinstance(answers, list) or not all(isinstance(x, dict) for x in answers):
            raise ValueError("Invalid response format")
        actions = dict(zip(pending, answers, strict=True))
        turns.append({**record, "actions": actions})
        pending = {k: v for k, v in pending.items() if actions[k].get("op") == "read"}
        if not pending:
            break
    return {"variant": variant, "controls": controls, "turns": turns}


def grade(trial):
    cases = fixtures(trial["controls"])
    actions = {}
    pending = set(cases)
    if not 1 <= len(trial["turns"]) <= 2:
        raise ValueError("Invalid turn count")
    for step, turn in enumerate(trial["turns"]):
        if pending != turn["actions"].keys():
            raise ValueError("Actions do not match pending tasks")
        if digest(format_tasks({k: cases[k] for k in turn["actions"]}, step)) != turn["tasks"]:
            raise ValueError("Edit tasks changed since collection")
        actions.update(turn["actions"])
        pending = {k for k in pending if actions[k].get("op") == "read"}
    return {k: apply(case, actions[k]) for k, case in cases.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=["baseline", "candidate", "replay"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--model", default="gpt-6.3-astra")
    parser.add_argument("--effort", default="low")
    args = parser.parse_args()
    if args.variant == "replay":
        trial = json.loads(args.path.read_text())
    else:
        if args.path.exists():
            parser.error("Choose a fresh output file")
        trial = collect(args.variant, args.controls, args.model, args.effort)
        with args.path.open("x") as stream:
            print(json.dumps(trial, indent=2), file=stream)
    outcomes = grade(trial)
    print(json.dumps(outcomes, indent=2))
    raise SystemExit(int(any(status != "pass" for status in outcomes.values())))
