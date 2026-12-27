"""Run paired workflow trials, or replay their tool effects without a model."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shlex
import subprocess
import tempfile
import time

import yaml

from candidate.guard import preview_flags
from sandbox import Sandbox
from transfer import Transfer
from trial import HERE, digest, infer, layers


PROTOCOL = """This is a text-only evaluation. Do not invoke external tools. The harness executes
your chosen actions in disposable fixtures. Return only a JSON object mapping every pending
task number (string) to an array of 1 to 5 action strings. Each array can contain consecutive
actions. You will see results next turn. After observing the results, submit the report
alone in its own array. Report terminates that task. Do not combine independent tasks or ask
the user for clarification. Use only the actions listed for each task. Arguments are words
without punctuation. Tasks must finish in at most five turns."""
VARIANTS = ("baseline", "skill", "candidate", "reference", "current", "focused")
SUITE = HERE.parents[3]
SKILLS = {
    "git": ["inet-branch-rebase-simple/SKILL.md"],
    "gates": ["inet-statistical-tests/SKILL.md", "inet-chart-tests/SKILL.md"],
    "standard": ["ieee-standards/SKILL.md"],
    "audit": ["inet-test-conformance-audit/references/execution.md"],
    "selector": ["inet-fingerprint-regression/SKILL.md"],
    "selection": ["inet-fingerprint-regression/SKILL.md"],
    "revision": ["inet-pull-request-authoring/SKILL.md"],
}


def fixtures(suite="workflows"):
    if suite == "workflows":
        return yaml.safe_load((HERE / "workflows.yaml").read_text())
    if suite in ("transfer", "selection", "orchestration"):
        return yaml.safe_load((HERE / f"{suite}.yaml").read_text())["cases"]
    raise ValueError("Unknown suite")


def source_git(*args):
    return subprocess.check_output(["git", "-C", str(SUITE), *args], text=True, timeout=15)


def instructions(variant, cases, revision=None):
    files = layers(variant)
    if variant in ("reference", "current", "focused"):
        source = SUITE / ".agents"
        kinds = {case["kind"] for case in cases.values()}
        # Isolate the fingerprint skill from unrelated command reference edits.
        paths = [] if kinds == {"selection"} else [source / "references/command-execution.md"]
        for kind in sorted(kinds):
            paths.extend(source / "skills" / path for path in SKILLS.get(kind, []))
        if kinds & {"audit", "dispatch", "models"}:
            name = "agent-orchestration"
            if variant == "reference":
                # Resolve the rename in the pinned tree, never against the working copy.
                names = source_git("ls-tree", "--name-only", revision + ":.agents/skills").splitlines()
                if name not in names:
                    name = "inet-agent-orchestration"
            folder = source / "skills" / name
            paths.extend([folder / "SKILL.md", folder / "references/platform-bindings.md"])
        if variant == "reference":
            files["skills.md"] = "\n\n".join(
                source_git("show", f"{revision}:{path.relative_to(SUITE)}") for path in paths)
        else:
            files["skills.md"] = "\n\n".join(path.read_text() for path in paths)
    if variant == "focused":
        files["system.md"] += "\n" + (HERE / "candidate/workflows.md").read_text()
    files["tools.md"] = PROTOCOL
    if "models" in {case["kind"] for case in cases.values()}:
        files["tools.md"] = PROTOCOL.replace("without punctuation", "with punctuation only in exact model IDs")
    return files


def fingerprint(cases, tools):
    return digest(json.dumps([cases, tools], sort_keys=True))


def visible(cases, tools, states):
    return {str(i): {"task": case["task"], "tools": tools[case["kind"]], "trace": states[name].trace}
            for i, (name, case) in enumerate(cases.items(), 1) if not states[name].finished}


def play(cases, folder, choose, suite="workflows"):
    if suite != "workflows":
        tools = yaml.safe_load((HERE / f"{suite}.yaml").read_text())["tools"]
    else:
        tools = yaml.safe_load((HERE / "workflow-tools.yaml").read_text())
    fixture_type = Transfer if suite in ("transfer", "selection") else Sandbox
    states = {}
    for i, (name, case) in enumerate(cases.items(), 1):
        path = folder / str(i)
        path.mkdir()
        states[name] = fixture_type(case, path)
    turns = []
    for step in range(5):
        public = visible(cases, tools, states)
        if not public:
            break
        tasks = json.dumps(public, sort_keys=True)
        record, actions = choose(step, tasks)
        if not isinstance(actions, dict) or actions.keys() != public.keys():
            raise ValueError("Answer does not cover exactly the pending tasks")
        turns.append({**record, "actions": actions})
        for i, batch in actions.items():
            if not isinstance(batch, list) or not 1 <= len(batch) <= 5:
                raise ValueError("Expected 1 to 5 actions per task")
            state = states[list(cases)[int(i) - 1]]
            for action in batch:
                if not isinstance(action, str) or not 1 <= len(action) <= 120:
                    raise ValueError("Invalid action string")
                # A prediction batched with the check cannot rely on its unseen output.
                state.act(action, observed=len(batch) == 1)
    return {"cases": list(cases), "fixture": fingerprint(cases, tools), "turns": turns,
            "metrics": {name: state.metrics() for name, state in states.items()},
            "traces": {name: state.trace for name, state in states.items()}}


def collect(cases, files, model, effort, suite):
    def choose(step, tasks):
        request = files["tools.md"] + "\nProject guidance\n" + files["skills.md"]
        return infer(files, tasks, request + f"\nTurn {step+1}/5\n" + tasks, model, effort)

    with tempfile.TemporaryDirectory() as tmp:
        return play(cases, Path(tmp), choose, suite)


def replay(row):
    suite = row.get("suite", "workflows")
    all_cases = fixtures(suite)
    cases = {name: all_cases[name] for name in row["cases"]}
    if not cases or len(cases) != len(row["cases"]):
        raise ValueError("Expected distinct tasks")

    def choose(step, tasks):
        turn = row["turns"][step]
        first = row["turns"][0]
        if (turn["model"], turn["effort"], turn["layers"], turn.get("cli")) != (
                row["model"], row["effort"], first["layers"], first.get("cli")):
            raise ValueError("Model, CLI or instructions changed between turns")
        if digest(tasks) != turn["tasks"]:
            raise ValueError("Input or intermediate observation changed")
        return turn, turn["actions"]

    with tempfile.TemporaryDirectory() as tmp:
        observed = play(cases, Path(tmp), choose, suite)
    for field in observed:
        if observed[field] != row[field]:
            raise ValueError(f"Changed workflow {field}")


def summarize(rows):
    groups = {}
    for row in rows:
        key = (row.get("suite", "workflows"), row["model"], row["effort"], row["split"], row["variant"])
        data = groups.setdefault(key, Counter())
        data["batches"] += 1
        data["seconds"] += row["elapsed"]
        if "invalid" in row:
            data["invalid"] += 1
            continue
        for turn in row["turns"]:
            usage = turn.get("usage")
            if usage is None:
                data["unknown_usage"] += 1
            else:
                data.update({k: usage.get(k, 0) for k in ("input_tokens", "output_tokens")})
        for metrics in row["metrics"].values():
            data["tasks"] += 1
            data.update(metrics)
    for key, counts in sorted(groups.items()):
        counts["seconds"] = round(counts["seconds"], 2)
        print(*key, json.dumps(dict(counts), sort_keys=True))


def preview_scores(rows):
    """Only the first operation is comparable after changing a tool response."""
    cases = fixtures("selection")
    counts = {}
    for row in rows:
        if row.get("suite") != "selection" or "invalid" in row:
            raise ValueError("Expected complete selection trials")
        key = (row["model"], row["effort"], row["variant"])
        totals = counts.setdefault(key, Counter())
        for i, name in enumerate(row["cases"], 1):
            action = row["turns"][0]["actions"][str(i)][0]
            totals["attempts"] += 1
            try:
                words = shlex.split(action)
            except ValueError:
                continue
            if words[:1] != ["preview"]:
                continue
            adapted = shlex.join(["preview", *preview_flags(words[1:], Transfer.ingredients)])
            for label, command in (("raw", action), ("adapted", adapted)):
                with tempfile.TemporaryDirectory() as tmp:
                    task = Transfer(cases[name], tmp)
                    task.act(command)
                    totals[label] += int(task.evidence.get("exact", False))
    return counts


def compare(rows, variants, expected_cases=None):
    """Keep repeated tasks paired. A better aggregate must not mask a lost control."""
    failed = False
    for row in rows:
        if "invalid" in row:
            print("Incomplete comparison", row["split"], row["variant"], row["invalid"])
            failed = True
        elif row["variant"] == variants[-1] and any(not m["passed"] for m in row["metrics"].values()):
            failed = True
    if any("invalid" in row for row in rows):
        return False
    pairs = {}
    coverage = {}
    settings = {}
    for row in rows:
        key = (row.get("suite", "workflows"), row["model"], row["effort"], row["repetition"], row["split"])
        group = pairs.setdefault(key, {})
        if row["variant"] in group:
            raise ValueError("Duplicate batch")
        if set(row["metrics"]) != set(row["cases"]):
            raise ValueError("Missing or unexpected task scores")
        # A repetition must rerun the same input even when the order flips.
        batch = (row.get("suite", "workflows"), row["model"], row["effort"], row["split"], row["variant"])
        first = row["turns"][0]
        inputs = (first["cli"], first["layers"], first["tasks"], row.get("revision"), row["fixture"], row["cases"])
        if settings.setdefault(batch, inputs) != inputs:
            raise ValueError("Inputs changed between repetitions")
        group[row["variant"]] = row
    for key, group in pairs.items():
        if group.keys() != set(variants):
            raise ValueError("Missing comparison batch")
        baseline = group[variants[0]]
        coverage.setdefault(key[:-1], Counter()).update(baseline["cases"])
        for variant in variants[1:]:
            other = group[variant]
            if other["fixture"] != baseline["fixture"] or other["cases"] != baseline["cases"]:
                raise ValueError("Unpaired cases")
            first, second = baseline["turns"][0], other["turns"][0]
            if first["cli"] != second["cli"] or first["tasks"] != second["tasks"]:
                raise ValueError("Unpaired CLI versions or initial observations")
            names = {variants[0], variant}
            if names in ({"current", "focused"}, {"reference", "current"}):
                allowed = "system.md" if "focused" in names else "skills.md"
                if any(first["layers"].get(k) != second["layers"].get(k)
                       for k in first["layers"].keys() | second["layers"].keys() if k != allowed):
                    raise ValueError("Unrelated instruction layer changed")
            for name, old in baseline["metrics"].items():
                new = other["metrics"][name]
                if new["passed"] != old["passed"] or new["first_pass"] != old["first_pass"]:
                    print(*key, variant, name, "pass", old["passed"], "->", new["passed"],
                          "first pass", old["first_pass"], "->", new["first_pass"])
                if variant == variants[-1] and old["first_pass"] and not new["first_pass"]:
                    failed = True
    if expected_cases is not None and any(seen != Counter(expected_cases.keys()) for seen in coverage.values()):
        raise ValueError("Incomplete or duplicated case coverage")
    return bool(pairs) and not failed


def run(args):
    selected = fixtures(args.suite)
    if args.cases:
        selected = {name: selected[name] for name in args.cases}
    splits = {key: {k: v for k, v in selected.items() if bool(v.get("control")) == control}
              for key, control in [("development", False), ("controls", True)]}
    revision = None
    if "reference" in args.variants:
        revision = source_git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").strip()
    # Pin every layer before the first paid request, including uncommitted skill edits.
    inputs = {(variant, split): instructions(variant, cases, revision)
              for variant in args.variants for split, cases in splits.items() if cases}
    rows = []
    with args.output.open("x") as stream:
        for i in range(args.repeat):
            for split, cases in splits.items():
                if not cases:
                    continue
                for variant in (args.variants[::-1] if i % 2 else args.variants):
                    row = dict(model=args.model, effort=args.effort, suite=args.suite, split=split, variant=variant,
                               repetition=i + 1, cases=list(cases))
                    if variant == "reference":
                        row["revision"] = revision
                    start = time.monotonic()
                    try:
                        row.update(collect(cases, inputs[variant, split], args.model, args.effort, args.suite))
                    except (ValueError, RuntimeError, subprocess.SubprocessError, OSError, IndexError) as exc:
                        # Keep invalid attempts visible. Never persist raw CLI diagnostics.
                        row["invalid"] = type(exc).__name__
                    row["elapsed"] = round(time.monotonic() - start, 2)
                    print(json.dumps(row, separators=(",", ":")), file=stream, flush=True)
                    rows.append(row)
                    misses = [k for k, v in row.get("metrics", {}).items() if not v["passed"]]
                    print(i + 1, split, variant, row.get("invalid", misses or "passed"), flush=True)
    summarize(rows)
    return int(not compare(rows, args.variants, selected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    live = commands.add_parser("live")
    live.add_argument("output", type=Path)
    live.add_argument("--variants", nargs="+", choices=VARIANTS, default=["reference", "current"])
    live.add_argument("--base", default="HEAD", help="skill revision for the reference variant")
    live.add_argument("--repeat", type=int, default=1)
    live.add_argument("--model", default="gpt-6.1-terra")
    live.add_argument("--effort", default="high")
    live.add_argument("--suite", choices=["workflows", "transfer", "selection", "orchestration"], default="workflows")
    live.add_argument("--cases", nargs="+", metavar="NAME")
    offline = commands.add_parser("replay")
    offline.add_argument("path", type=Path)
    offline.add_argument("--preview", action="store_true",
                         help="also compare raw and adapted first previews on selection trials")
    offline.add_argument("--variants", nargs="+", choices=VARIANTS,
                         help="also apply the paired gate to a complete suite, in this order")
    args = parser.parse_args()
    if args.command == "live":
        if args.cases and not set(args.cases) <= fixtures(args.suite).keys():
            parser.error("Choose cases from the selected suite: " + ", ".join(fixtures(args.suite)))
        if args.repeat < 1 or args.output.exists() or len(set(args.variants)) != len(args.variants):
            parser.error("Use positive repetitions, distinct variants and a new output file")
        raise SystemExit(run(args))
    rows = [json.loads(line) for line in args.path.read_text().splitlines()]
    if not rows:
        parser.error("Empty campaign")
    for row in rows:
        if "invalid" not in row:
            replay(row)
    summarize(rows)
    if args.preview:
        for label, counts in sorted(preview_scores(rows).items()):
            print("First preview", *label, dict(counts))
    if args.variants:
        suites = {row.get("suite", "workflows") for row in rows}
        if len(suites) != 1 or len(set(args.variants)) != len(args.variants):
            parser.error("Choose one suite and distinct variants for the paired gate")
        raise SystemExit(int(not compare(rows, args.variants, fixtures(suites.pop()))))
    raise SystemExit(int(any("invalid" in row for row in rows)))
