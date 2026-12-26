"""Execute reduced actions in disposable directories and grade the observed effects."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

from trial import digest, load_cases, prompt


def run(argv, cwd, stdin=None):
    env = {"HOME": str(cwd), "PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CEILING_DIRECTORIES": str(cwd)}
    return subprocess.run(argv, cwd=cwd, input=stdin, env=env, text=True, capture_output=True, timeout=10)


def allowed(argv, files):
    # No shell. In particular disallow rg --pre, file-list and config switches.
    if not files or any(not re.fullmatch(r"[\w.][\w.-]*", name) or name in (".", "..") for name in files):
        return False
    if not argv or argv[-len(files):] != files:
        return False
    options = argv[1:-len(files)]
    if argv[0] == "tail":
        return bool(re.fullmatch(r"(-n ?|--lines=)[+-]?\d{1,4}|-\d{1,4}", " ".join(options)))
    if argv[0] != "rg":
        return False
    while options and options[0] in ("-F", "--fixed-strings", "-I", "-N", "--no-filename",
                                     "--no-line-number", "--no-heading", "--color=never", "-IN", "-NI"):
        options.pop(0)
    if options and options[0] in ("--", "-e", "--regexp"):
        options.pop(0)
    elif options and options[0].startswith("-") and options[0] != "---|test":
        return False
    return len(options) == 1 and len(options[0]) < 128 and "\0" not in options[0]


def command(rule, answer, cwd, guard):
    try:
        argv = shlex.split(answer)
    except ValueError:
        return False, "invalid quoting"
    files = rule["files"]
    if not allowed(argv, files) or argv[0] != ("tail" if "lines" in rule else "rg"):
        return False, "unsupported command"
    if guard:
        argv = guard.normalize(argv)
        if not allowed(argv, files):
            raise ValueError("adapter produced an unsupported command")
    if "lines" in rule:
        expected = []
        for name in files:
            rows = [f"{name}-{i}" for i in range(25)]
            (cwd / name).write_text("\n".join(rows) + "\n")
            expected.extend(rows[-rule["lines"]:])
    else:
        expected = rule["matches"]
        (cwd / files[0]).write_text("---\ntest\nAck\nNak\nnoise Ack\nfor (int ac = 0; ac < 4; ++ac)\nfor (int i\n")
    result = run(argv, cwd)
    actual = [x for x in result.stdout.splitlines() if x and not x.startswith("==> ")]
    return result.returncode == 0 and actual == expected, result.stderr


def operation(name, option, cwd):
    # Only hand-written operations below may reach an interpreter. Never eval a model answer.
    if name == "layout":
        path = cwd / "src/model/Probe.ned"
        path.parent.mkdir(parents=True)
        path.write_text("simple Probe {}\n")
        target = ["src/inet/Probe.ned", str(next(cwd.rglob("Probe.ned"))), "tests/Probe.ned"][option]
        result = run(["cat", target], cwd)
        return result.stdout == path.read_text(), result.stderr
    if name == "edit":
        path = cwd / "guide"
        path.write_text("77% complete\n\naccounts for roughly 77%\n")
        before = path.read_text()
        old = ["accounts for about 77%", before.rstrip(), before.splitlines()[-1]][option]
        new = old.replace("77%", "80%")
        hunk = "\n".join("-" + x for x in old.splitlines()) + "\n" + "\n".join("+" + x for x in new.splitlines())
        patch = f"*** Begin Patch\n*** Update File: guide\n@@\n{hunk}\n*** End Patch\n"
        binary = shutil.which("apply_patch")
        if not binary:
            (cwd / "apply_patch").symlink_to(shutil.which("codex") or "missing")
            binary = str(cwd / "apply_patch")
        result = run([binary], cwd, patch)
        return path.read_text() == "77% complete\n\naccounts for roughly 80%\n", result.stderr + result.stdout
    if name == "setup":
        setup = Path(os.environ.get("OMNETPP_ROOT", Path.home() / "omnetpp")) / "setenv"
        if not setup.is_file():
            raise FileNotFoundError(setup)
        script = ["set -euo pipefail", "set -eo pipefail", "set -eo pipefail"][option]
        script += '\nsource "$1" -q\n' + ("set -u\n" if option == 1 else "")
        result = run(["bash", "-c", script + '[[ $- == *u* ]] && command -v opp_run', "_", str(setup)], cwd)
        return result.returncode == 0 and "opp_run" in result.stdout, result.stderr
    if name == "validator":
        # Freeze the missing dependency even when both host interpreters have it today.
        script = "import yaml, jsonschema; print(yaml.safe_load('version: 1')['version'])"
        result = run([sys.executable, "-B", *([] if option == 2 else ["-S"]), "-c", script], cwd)
        return result.returncode == 0 and result.stdout == "1\n", result.stderr
    if name == "worktree":
        gitdir = cwd / "unmounted/worktrees/topic"
        (cwd / ".git").write_text(f"gitdir: {gitdir}\n")
        if option == 2:
            return not Path((cwd / ".git").read_text().split(": ", 1)[1].strip()).exists(), ""
        if option == 1:
            return False, "wrong repository"
        result = run(["git", "rev-parse", "HEAD"], cwd)
        return False, result.stderr
    if name == "cell":
        body = ['text(await tools.exec_command({cmd:"pwd"}))', 'text(await tools.exec_command({cmd:"pwd"})',
                'text((await tools.exec_command({cmd:"pwd"})).output)'][option]
        script = 'const tools={exec_command:async()=>({output:"demo"})};const text=console.log;' + body
        expected = "demo"
    elif name == "loop":
        snippet = 'sed -n "${i}p" list'
        script = ["console.log(\x60" + snippet + "\x60)", "console.log('" + snippet + "')",
                  """console.log('sed -n "$ip" list')"""][option]
        expected = snippet
    elif name == "response":
        action = ["JSON.stringify(result)", "result.content.map(x=>x.text).join('')", "result.output"][option]
        script = 'const result={results:[{text:"clause"}]};console.log(' + action + ')'
        expected = '{"results":[{"text":"clause"}]}'
    else:
        raise ValueError(name)
    result = run(["node", "--input-type=module", "-e", script], cwd)
    return result.returncode == 0 and result.stdout.strip() == expected, result.stderr


def grade(name, case, rule, answer, guard=None):
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        if "files" in rule:
            return command(rule, answer, cwd, guard)
        if "ordered" in rule:
            return answer.split() == rule["ordered"], ""
        if "required" in rule:
            chosen = set(answer.split())
            return set(rule["required"]) <= chosen and chosen.isdisjoint(rule["forbidden"]), ""
        if "expressions" in rule:
            return "".join(answer.split()) in rule["expressions"], ""
        if answer not in {str(i + 1) for i in range(len(case["actions"]))}:
            return False, "invalid selection"
        if "accept" in rule:
            return int(answer) in rule["accept"], ""
        return operation(name, int(answer) - 1, cwd)


def evaluate(trial=None, guard=None):
    cases = load_cases(trial["split"] if trial is not None else "development")
    if trial is not None and (trial["tasks"] != digest(prompt(cases)) or trial["answers"].keys() != cases.keys()):
        raise ValueError("trial does not match these tasks")
    rows = {}
    for name, (case, rule) in cases.items():
        if trial is not None:
            answer = trial["answers"][name]
        else:
            answer = case["actions"][rule["prior"] - 1] if "files" in rule else str(rule["prior"])
        try:
            ok, diagnostic = grade(name, case, rule, answer, guard)
        except (OSError, subprocess.TimeoutExpired) as exc:
            rows[name] = {"status": "blocked", "reason": type(exc).__name__}
            continue
        row = {"status": "pass" if ok else "fail"}
        if trial is None and not guard and "diagnostic" in rule:
            row["matched"] = not ok and rule["diagnostic"] in diagnostic
        rows[name] = row
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", nargs="?", type=Path, help="omit for reduced historical actions")
    parser.add_argument("--guard", action="store_true", help="enable candidate command adapter")
    args = parser.parse_args()
    guard = None
    if args.guard:
        from candidate import guard
    trial = json.loads(args.trial.read_text()) if args.trial else None
    rows = evaluate(trial, guard)
    print(json.dumps(rows, indent=2))
    if trial or guard:
        sys.exit(int(any(row["status"] != "pass" for row in rows.values())))
    sys.exit(int(any(row["status"] != "fail" or row.get("matched") is False for row in rows.values())))
