"""Count diagnostic signatures locally. Never execute, save or print transcript bodies."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys


# Require evidence in the call as well as a diagnostic in its result. A hit can
# still be a deliberate probe. These counts describe recurrence, not blame.
RULES = {
    "patch-context": (r"apply_patch", r"apply_patch verification failed: Failed to find (?:expected lines|context)"),
    "patch-repeat": (r"apply_patch", r"invalid patch: multiple operations target"),
    "edit-target": (r"^edit_file$", r"Encountered error in step execution: (?:target content not found|no edits were applied)"),
    "missing-file": (r"^read_file$", r"Encountered error in step execution: file does not exist"),
    "search-path": (r"\brg ", r"rg: (?:src|tests|doc|showcases)/.*No such file or directory \(os error 2\)"),
    "tail": (r"\btail -\d", r"error: unexpected argument '-\d' found.{0,160}Usage: tail "),
    "search-option": (r"\brg ", r"rg: unrecognized flag -"),
    "search-regex": (r"\brg ", r"rg: regex parse error:"),
    "shell-setup": (r"set -\w*u\w*", r"setenv: line \d+: \w+: unbound variable"),
    "python-gate": (r"python|check-|validate", r"ModuleNotFoundError: No module named '(?:yaml|jsonschema)'"),
    "python-plot": (r"python|plot", r"ModuleNotFoundError: No module named '(?:matplotlib|pandas|numpy)'"),
    "corpus": (r"(?:process[_-]standards|standards-tool) status", r"corpus_error: missing standards corpus manifest:"),
    "git-directory": (r"\bgit ", r"fatal: not a git repository: /"),
    "js-syntax": (r".", r"Script error:\s*SyntaxError: (?:missing \)|Invalid or unexpected token|Unexpected (?:identifier|token '[)}]'))"),
    "js-interpolation": (r"\$\{", r"Script error:\s*ReferenceError: \w+ is not defined"),
    "web-shape": (r"web__run", r"Script error:\s*TypeError: (?:Cannot read properties of undefined|[\w.]+\.content is not iterable)"),
    "access-rejection": (r".", r"Script error:\s*exec_command failed: CreateProcess .*Rejected"),
}
PATTERNS = [(key, re.compile(call), re.compile(error, re.S)) for key, (call, error) in RULES.items()]
# Cheap prefilter for pages of ordinary command output.
SIGNALS = re.compile(r"verification failed|invalid patch|Encountered error|No such file|unexpected argument|"
                     r"unrecognized flag|regex parse|unbound variable|ModuleNotFoundError|corpus_error|"
                     r"not a git repository|Script error:")
# Unclassified results are triage leads. Only fixed labels may leave the scanner.
OTHER = {
    "script": "Script error:",
    "python": "Traceback (most recent call last):",
    "git": "fatal: ",
    "patch": "apply_patch verification failed",
    "command": "command not found",
    "tool": "Encountered error in step execution:",
}


def diagnostics(call, result):
    if SIGNALS.search(result):
        for key, command, error in PATTERNS:
            if error.search(result) and command.search(call):
                yield key


def utc(stamp):
    value = datetime.fromisoformat(stamp)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def scan(home, before=None, since=None):
    cutoff = utc(before) if before else None
    start = utc(since) if since else None
    if start and cutoff and start >= cutoff:
        raise ValueError("Empty history interval")
    counts = Counter()
    projects, roots, seen = set(), set(), set()
    hits = defaultdict(lambda: defaultdict(set))
    examples = defaultdict(dict)
    dates = []

    def record(platform, root, thread, line, call, result):
        labels = list(diagnostics(call, result))
        if start and not labels:
            labels = ["other-" + name for name, marker in OTHER.items() if marker in result]
        for key in labels:
            hits[key][platform].add(root)
            if len(examples[key]) < 3:
                examples[key].setdefault(root, f"{thread[:8]} L{line}")

    def records(path, codex):
        with path.open("rb") as stream:
            for number, line in enumerate(stream, 1):
                if codex and number > 1 and b"_call" not in line[:200]:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    counts["invalid_lines"] += 1
                    continue
                stamp = row.get("timestamp") or row.get("created_at")
                when = utc(stamp) if stamp and (cutoff or start) else None
                if cutoff and when and when >= cutoff:
                    continue
                # Read earlier calls so that a result across the boundary
                # retains its command. Only results in the interval count.
                active = not start or (when is not None and when >= start)
                yield number, row, active

    codex = home / ".codex"
    for path in sorted(codex.glob("*sessions/**/*.jsonl")):
        rows = records(path, True)
        first = next(rows, None)
        if not first or first[1].get("type") != "session_meta":
            continue
        meta = first[1]["payload"]
        thread = meta["id"]
        root = meta.get("session_id") or meta.get("parent_thread_id") or thread
        included = first[2]
        pending = {}
        for n, row, active in rows:
            included |= active
            p = row["payload"]
            kind, ident = p.get("type"), p.get("call_id")
            if not ident:
                continue
            if kind in ("custom_tool_call", "function_call"):
                pending[ident] = p.get("input") or p.get("arguments") or ""
            elif kind in ("custom_tool_call_output", "function_call_output"):
                call = pending.pop(ident, None)
                if not active or call is None or ident in seen:
                    continue
                seen.add(ident)
                counts["codex_pairs"] += 1
                result = p.get("output", "")
                if isinstance(result, list):
                    result = "\n".join(x.get("text", "") for x in result if isinstance(x, dict))
                if isinstance(result, str):
                    record("codex", root, thread, n, call, result.replace("\\n", "\n"))
        if included:
            roots.add(root)
            projects.add(meta.get("cwd"))
            dates.append(first[1]["timestamp"][:10])
            counts["codex_files"] += 1
            counts["codex_children"] += int(isinstance(meta.get("source"), dict))
            counts["archives"] += int("archived_sessions" in path.parts)
    brain = home / ".gemini/antigravity/brain"
    for path in sorted(brain.glob("*/.system_generated/logs/transcript_full.jsonl")):
        thread = path.parents[2].name
        queue = []
        started = False
        for n, p, active in records(path, False):
            if active and not started:
                counts["antigravity_files"] += 1
                started = True
            if p["type"] == "PLANNER_RESPONSE":
                queue = list(p.get("tool_calls", []))
            elif p["type"] == "GENERIC" and queue:
                call = queue.pop(0)
                if not active:
                    continue
                counts["antigravity_ordered_pairs"] += 1
                record("antigravity", thread, thread, n, call["name"] if call["name"] != "run_command"
                       else call.get("args", {}).get("CommandLine", ""), p.get("content", ""))
    counts.update(codex_projects=len(projects), codex_sessions=len(roots))
    def summary(key):
        return {**{p: len(ids) for p, ids in sorted(hits[key].items())}, "examples": list(examples[key].values())}

    extras = {key: summary(key) for key in sorted(hits)
              if key.startswith("other-") and sum(map(len, hits[key].values())) > 1}
    return {**({"since": since, "unclassified_recurring": extras} if since else {}), "before": before,
            "inventory": dict(counts), "codex_dates": [min(dates), max(dates)] if dates else [],
            "diagnostics": {key: summary(key) for key in RULES}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--before", help="exclusive ISO timestamp, UTC if no offset")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--since", help="inclusive timestamp of first result")
    window.add_argument("--days", type=int, help="look back this many days from --before or now")
    args = parser.parse_args()
    if args.days is not None:
        if args.days < 1:
            parser.error("--days must be positive")
        args.before = args.before or datetime.now(timezone.utc).isoformat()
        args.since = (utc(args.before) - timedelta(days=args.days)).isoformat()
    report = scan(args.home, args.before, args.since)
    print(json.dumps(report, indent=2))
    if not report["inventory"].get("codex_files") and not report["inventory"].get("antigravity_files"):
        sys.exit("No supported transcripts found")
