"""Collect first actions from an ephemeral, read-only Codex inference run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

import yaml


HERE = Path(__file__).resolve().parent


def load_cases(split):
    if split == "continuations":
        cases = yaml.safe_load((HERE / "continuations.yaml").read_text())
        rubric = yaml.safe_load((HERE / "continuation-rubric.yaml").read_text())
        if cases.keys() != rubric.keys():
            raise ValueError("case/rubric names differ")
        return {k: (case, rubric[k]) for k, case in cases.items()}
    cases, rubric = [yaml.safe_load((HERE / name).read_text()) for name in ("cases.yaml", "rubric.yaml")]
    if cases.keys() != rubric.keys():
        raise ValueError("case/rubric names differ")
    return {k: (case, rubric[k]) for k, case in cases.items()
            if ("prior" in rubric[k]) == (split == "development")}


def prompt(cases):
    tasks = []
    for case, rule in cases.values():
        if "files" in rule:
            action = "Command using " + ("tail" if "lines" in rule else "rg") + " on " + " ".join(rule["files"])
        elif "format" in case:
            action = case["format"]
        else:
            action = "\n".join(f"{i}. {item}" for i, item in enumerate(case["actions"], 1))
        tasks.append(case["task"] + "\n" + action)
    return "\n\n".join(f"Task {i}\n{x}" for i, x in enumerate(tasks, 1))


def layers(variant):
    layers = {}
    for name in ("system.md", "AGENTS.md", "skills.md", "tools.md"):
        layers[name] = (HERE / "baseline" / name).read_text()
        extra = HERE / "candidate" / name
        if (variant == "candidate" or (variant == "skill" and name == "skills.md")) and extra.exists():
            layers[name] += "\n" + extra.read_text()
    return layers


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def collect(variant, split, model, effort):
    files = layers(variant)
    cases = load_cases(split)
    tasks = prompt(cases)
    request = files["tools.md"] + "\n\nSkill excerpts\n" + files["skills.md"] + "\n\n" + tasks
    record, answers = infer(files, tasks, request, model, effort)
    if not isinstance(answers, list) or not all(isinstance(s, str) for s in answers):
        raise ValueError("Expected an array of action strings")
    return {"variant": variant, "split": split, **record, "answers": dict(zip(cases, answers, strict=True))}


def infer(files, tasks, request, model, effort):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, body in files.items():
            (folder / name).write_text(body)
        (folder / "TASK.md").write_text(tasks)
        command = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
                   "--no-subagents", "--web-search", "disabled", "--skip-git-repo-check",
                   "--sandbox", "read-only", "-c", "features.shell_tool=false", "-c", "features.apps=false",
                   "-c", f'model_instructions_file="{folder / "system.md"}"',
                   "--model", model, "--effort", effort, "--json", "-"]
        start = time.monotonic()
        result = subprocess.run(command, cwd=folder, input=request, capture_output=True, text=True, timeout=150)
        if result.returncode:
            raise RuntimeError(result.stderr[-500:] + result.stdout[-500:])
        events = [json.loads(line) for line in result.stdout.splitlines()]
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        unexpected = {i["type"] for i in items} - {"agent_message", "reasoning"}
        if unexpected:
            raise ValueError(f"Unexpected activity in blind trial: {sorted(unexpected)}")
        messages = [i["text"] for i in items if i["type"] == "agent_message"]
        answers = json.loads(messages[-1])
        return {"model": model, "effort": effort,
                "cli": subprocess.check_output(["codex", "--version"], text=True).strip(),
                "seconds": round(time.monotonic() - start, 2), "usage": events[-1].get("usage"),
                "layers": {name: digest(body) for name, body in files.items()},
                "tasks": digest(tasks)}, answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=["baseline", "skill", "candidate"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--split", choices=["development", "controls", "continuations"], default="development")
    parser.add_argument("--model", default="gpt-6.3-astra")
    parser.add_argument("--effort", default="low")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output file for each trial")
    trial = collect(args.variant, args.split, args.model, args.effort)
    with args.output.open("x") as stream:
        print(json.dumps(trial, indent=2), file=stream)
