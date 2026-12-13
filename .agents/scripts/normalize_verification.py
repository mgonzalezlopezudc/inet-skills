#!/usr/bin/env python3
"""Normalize unit/module, fingerprint, and opp_repl output into schema v1 envelopes."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import jsonschema


ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
COUNT_PATTERNS = (
    re.compile(r"\bRan\s+(\d+)\s+tests?\b", re.IGNORECASE),
    re.compile(r"\b(\d+)\s+TOTAL\b", re.IGNORECASE),
)
NATIVE_SUMMARY_RE = re.compile(
    r"PASS:\s*(\d+)\s+FAIL:\s*(\d+)\s+ERROR:\s*(\d+)\s+"
    r"EXPECTEDFAIL:\s*(\d+)\s+SKIPPED:\s*(\d+)"
)
UNCHANGED_RESULTS = {"PASS", "KEEP", "IDENTICAL"}
CHANGED_RESULTS = {"UPDATE", "INSERT", "DIVERGENT", "DIFFERENT"}
# Comparison verdicts are uppercase tokens. Avoid matching prose such as "2 different inputs".
RESULT_PATTERN = (
    r"(PASS|FAIL(?:ED)?|ERROR|SKIP|CANCEL|KEEP|INSERT|UPDATE|"
    r"(?-i:IDENTICAL|DIVERGENT|DIFFERENT)(?=\s*(?:$|[,(]|\bin\b)))\b"
    r"(?:\s+\((expected|unexpected)\))?"
)
# Counts begin a summary or follow a summary delimiter. A detail such as
# "examples/test -r 7 FAIL (unexpected)" identifies a run, not seven cases.
RESULT_COUNT_RE = re.compile(r"(?:^|[:,(])\s*(\d+)\s+" + RESULT_PATTERN, re.I)
OUTCOME_RE = re.compile(r"(?<!\S)" + RESULT_PATTERN + r"(?=\s|$|,)", re.I)
SINGLE_RESULT_RE = re.compile(r"\bresult:\s*" + RESULT_PATTERN, re.I)
CONSOLE_RESULT_RE = re.compile(r"\(1 (?:sequential|concurrent)\):\s*" + RESULT_PATTERN, re.I)
EMPTY_SELECTION_RE = re.compile(
    r"\bSelected (?:none of the validation tests|0 of \d+ (?:[\w-]+ tests|simulations)) for the changes\b",
    re.IGNORECASE,
)
ZERO_PATTERNS = (
    re.compile(r"\bno tests? (?:selected|matched|found)\b", re.IGNORECASE),
    re.compile(r"\b0 tests?\b", re.IGNORECASE),
    re.compile(r"\b(?:testing|tested|updating)\b[^\n]*:\s*empty\b", re.IGNORECASE),
    re.compile(r"\bEmpty\s+[^\n]*\s+result\b", re.IGNORECASE),
    re.compile(r"\bSKIP\s+(?:\((?:un)?expected\)\s+)?\(Dry run\)", re.IGNORECASE),
)
BUILD_ERROR_PATTERNS = (
    re.compile(r"\b(?:fatal )?error:", re.IGNORECASE),
    re.compile(r"\bundefined reference\b", re.IGNORECASE),
    re.compile(r"\bcompilation terminated\b", re.IGNORECASE),
    re.compile(r"\bmake(?:\[\d+\])?: \*\*\*", re.IGNORECASE),
    re.compile(r"\bbuild failed\b", re.IGNORECASE),
)
ASSERTION_PATTERNS = (
    re.compile(r"\bassert(?:ion)?(?: failed| failure)?\b", re.IGNORECASE),
    re.compile(r"\bexpected\b.*\b(?:actual|got|but)\b", re.IGNORECASE),
)
COMPARISON_RE = re.compile(
    r"(?:^[ \t]*|\b(?i:verdict|comparison|result)[ \t]*[:=][ \t]*|\bFAIL\s+\()"
    r"(?:DIVERGENT|DIFFERENT)(?=[ \t]*(?:$|[,:)]))", re.M
)
CHANGE_PATTERNS = (
    COMPARISON_RE,
    re.compile(r"\bfingerprint mismatch(?:[!:)]|$)", re.I | re.M),
    re.compile(r"[(,]\s*[1-9]\d* (?:different|only_stored|only_current)(?=[,)])"),
)
MISMATCH_PATTERNS = (
    *CHANGE_PATTERNS,
    re.compile(r"\bunexpected\b", re.IGNORECASE),
)
RUNNER_ERROR_PATTERNS = (
    re.compile(r"\bERROR\b"),
    re.compile(r"\bnon-zero exit code\b", re.IGNORECASE),
    re.compile(r"\bmalformed\b", re.IGNORECASE),
)
FAIL_PATTERNS = (
    re.compile(r"\bFAIL(?:ED)?\b", re.IGNORECASE),
    re.compile(r"\bfailures?\s*[=:]", re.IGNORECASE),
)
PASS_PATTERNS = (
    re.compile(r"^OK$", re.MULTILINE),
    re.compile(r"\bPASS(?:ED)?\b", re.IGNORECASE),
    re.compile(r"\bKEEP\b"),
)


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text).replace("\r\n", "\n")


ResultCounts = dict[tuple[str, str | None], int]


def parse_cases(text: str, counts: ResultCounts) -> int | None:
    if counts:
        return sum(n for (result, _), n in counts.items() if result not in {"SKIP", "CANCEL"})
    for pattern in COUNT_PATTERNS:
        values = pattern.findall(text)
        if values:
            return int(values[-1])
    return None


def normalize_result_name(result: str) -> str:
    return "FAIL" if result.upper() == "FAILED" else result.upper()


def result_counts(text: str) -> ResultCounts:
    # opp_repl prints failed groups as indented detail after the outer summary.
    # Keep the last summary at the shallowest level, including an empty selection.
    selected = {}
    depth = None
    for line in reversed(text.splitlines()):
        indent = len(line) - len(line.lstrip())
        if depth is not None and indent >= depth:
            continue
        if line.lstrip().startswith("Aggregate result:"):
            continue
        native = NATIVE_SUMMARY_RE.fullmatch(line.strip())
        if native:
            passed, failed, errored, expected_failures, skipped = map(int, native.groups())
            selected = {
                ("PASS", None): passed,
                ("FAIL", None): failed,
                ("ERROR", None): errored,
                ("FAIL", "expected"): expected_failures,
                ("SKIP", None): skipped,
            }
        elif console := CONSOLE_RESULT_RE.search(line):
            selected = {result_key(*console.groups()): 1}
        elif matches := RESULT_COUNT_RE.findall(line):
            counts: ResultCounts = {}
            for count, result, expectation in matches:
                key = result_key(result, expectation)
                counts[key] = counts.get(key, 0) + int(count)
            selected = counts
        elif single := SINGLE_RESULT_RE.search(line):
            selected = {result_key(*single.groups()): 1}
        elif re.search(r"\b0 TOTAL\b", line) or any(p.search(line) for p in ZERO_PATTERNS):
            selected = {("TOTAL", None): 0}
        else:
            continue
        if indent == 0:
            break
        depth = indent
    return selected


def result_key(result: str, expectation: str | None) -> tuple[str, str | None]:
    return normalize_result_name(result), expectation.lower() if expectation else None


def first_failure(text: str) -> dict[str, Any] | None:
    classified = (
        ("build", BUILD_ERROR_PATTERNS),
        ("assertion", ASSERTION_PATTERNS),
        ("mismatch", MISMATCH_PATTERNS),
        ("runner", RUNNER_ERROR_PATTERNS),
    )
    for line_number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or NATIVE_SUMMARY_RE.fullmatch(stripped) or stripped.startswith("Aggregate result:"):
            continue
        outcomes = OUTCOME_RE.findall(stripped)
        if any(tag.lower() == "expected" for _, tag in outcomes) and all(
            tag.lower() == "expected" or (not tag and result.upper() in UNCHANGED_RESULTS)
            for result, tag in outcomes
        ):
            continue
        for kind, patterns in classified:
            if any(pattern.search(stripped) for pattern in patterns):
                return {"kind": kind, "summary": stripped[:500], "source_line": line_number}
    return None


def detect_changed_result(text: str, runner: str, counts: ResultCounts) -> bool | None:
    if runner not in {"fingerprint", "opp_repl"}:
        return None
    results = {result for (result, _), n in counts.items() if n}
    if results & CHANGED_RESULTS or any(p.search(text) for p in CHANGE_PATTERNS):
        return True
    if results & UNCHANGED_RESULTS and not results & {"ERROR", "FAIL"}:
        return False
    return None


def classify_status(text: str, runner: str, exit_code: int | None, cases: int | None, counts: ResultCounts) -> str:
    if cases == 0:
        return "NOT_RUN"
    active = {(result, expectation) for (result, expectation), count in counts.items() if count}
    if any(result == "ERROR" and expectation != "expected" for result, expectation in active):
        return "ERROR"
    if "Test results differ from expected results" in text:
        if re.search(r"\bERROR\b(?!\s*\(expected\))", text):
            return "ERROR"
        return "FAIL"
    if any(result in {"PASS", "FAIL", "SKIP", "CANCEL"} and expectation == "unexpected"
           for result, expectation in active) or ("FAIL", None) in active:
        return "FAIL"
    if runner in {"fingerprint", "opp_repl"} and (
        any(result in CHANGED_RESULTS for result, _ in active)
        or COMPARISON_RE.search(text)
    ):
        return "INCONCLUSIVE" if exit_code in (None, 0) else "ERROR"
    if "Test results equals to expected results" in text or (
        active and all(expectation == "expected" or result in UNCHANGED_RESULTS
                       for result, expectation in active)
    ):
        return "PASS" if exit_code in (None, 0) else "ERROR"
    if any(pattern.search(text) for pattern in BUILD_ERROR_PATTERNS):
        return "ERROR"
    if any(pattern.search(text) for pattern in RUNNER_ERROR_PATTERNS):
        return "ERROR"
    if any(pattern.search(text) for pattern in FAIL_PATTERNS):
        return "FAIL"
    if exit_code not in (None, 0):
        return "ERROR"
    if cases is not None and cases > 0 and any(pattern.search(text) for pattern in PASS_PATTERNS):
        return "PASS"
    return "INCONCLUSIVE"


AUTO_DETECT = object()


def normalize(
    *,
    text: str,
    runner: str,
    command: str,
    working_directory: str,
    build_mode: str | None,
    selector: str | None,
    configuration: str | None,
    run: int | str | None,
    seed: int | None,
    exit_code: int | None,
    artifacts: list[str],
    flaky: bool,
    not_run_reason: str | None = None,
    changed_result_observed: bool | None | object = AUTO_DETECT,
    changed_result_expected: bool | None = None,
    changed_result_approved: bool | None = None,
) -> dict[str, Any]:
    if runner not in {"unit", "module", "fingerprint", "opp_repl"}:
        raise ValueError(f"unsupported runner: {runner}")
    clean = strip_ansi(text)
    counts = result_counts(clean)
    cases = parse_cases(clean, counts)
    # Some map-based runners return without printing a task summary.
    if cases is None and exit_code in (None, 0) and EMPTY_SELECTION_RE.search(clean):
        cases = 0
    status = "NOT_RUN" if not_run_reason else classify_status(clean, runner, exit_code, cases, counts)
    if status == "NOT_RUN" and not_run_reason is None:
        not_run_reason = "zero cases executed by runner"
    failure = first_failure(clean) if status in {"FAIL", "ERROR"} else None
    observed = (
        changed_result_observed
        if changed_result_observed is not AUTO_DETECT
        else detect_changed_result(clean, runner, counts)
    )
    return {
        "schema_version": 1,
        "command": command,
        "working_directory": working_directory,
        "build_mode": build_mode,
        "runner": runner,
        "selector": selector,
        "configuration": configuration,
        "run": run,
        "seed": seed,
        "cases_executed": cases,
        "status": status,
        "exit_code": exit_code,
        "not_run_reason": not_run_reason,
        "first_causal_failure": failure,
        "artifacts": list(dict.fromkeys(artifacts)),
        "flaky": flaky,
        "changed_result": {
            "observed": observed,
            "expected": changed_result_expected,
            "approved": changed_result_approved,
        },
        "adapter": {"name": "normalize_verification", "version": 1},
    }


def optional_bool(value: str) -> bool | None:
    return {"true": True, "false": False, "unknown": None}[value]


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", required=True, choices=["unit", "module", "fingerprint", "opp_repl"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--command", required=True)
    parser.add_argument("--working-directory", required=True)
    parser.add_argument("--build-mode")
    parser.add_argument("--selector")
    parser.add_argument("--configuration")
    runs = parser.add_mutually_exclusive_group()
    runs.add_argument("--run", type=lambda value: int(value) if value.isdecimal() else value,
                      help="run number or iteration-variable filter")
    runs.add_argument("--run-filter", dest="run", help="preserve a filter as text even if numeric")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--exit-code", type=int)
    parser.add_argument("--artifact", action="append", default=[])
    parser.add_argument("--flaky", action="store_true")
    parser.add_argument(
        "--not-run-reason",
        help="explicit missing capability or selection reason that makes the result NOT_RUN",
    )
    parser.add_argument("--changed-result-observed", choices=["true", "false", "unknown"])
    parser.add_argument("--changed-result-expected", choices=["true", "false", "unknown"])
    parser.add_argument("--changed-result-approved", choices=["true", "false", "unknown"])
    parser.add_argument("--schema", type=Path, help="schema path; defaults to repository schema v1")
    parser.add_argument("--output", type=Path, help="write JSON here instead of stdout")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    result = normalize(
        text=args.input.read_text(encoding="utf-8", errors="replace"),
        runner=args.runner,
        command=args.command,
        working_directory=args.working_directory,
        build_mode=args.build_mode,
        selector=args.selector,
        configuration=args.configuration,
        run=args.run,
        seed=args.seed,
        exit_code=args.exit_code,
        artifacts=args.artifact,
        flaky=args.flaky,
        not_run_reason=args.not_run_reason,
        changed_result_observed=(
            optional_bool(args.changed_result_observed)
            if args.changed_result_observed is not None
            else AUTO_DETECT
        ),
        changed_result_expected=(
            optional_bool(args.changed_result_expected)
            if args.changed_result_expected is not None
            else None
        ),
        changed_result_approved=(
            optional_bool(args.changed_result_approved)
            if args.changed_result_approved is not None
            else None
        ),
    )
    schema_path = args.schema or (
        Path(__file__).resolve().parents[1]
        / "schemas"
        / "verification-result-v1.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(result, schema)
    serialized = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(serialized, encoding="utf-8")
    else:
        sys.stdout.write(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
