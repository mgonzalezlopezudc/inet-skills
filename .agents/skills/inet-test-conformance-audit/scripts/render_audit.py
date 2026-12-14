#!/usr/bin/env python3
"""Validate and render one pinned INET test audit directory."""

import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path, PurePosixPath
import re
import sys


COLORS = {
    "Correct": "#00733e",
    "Wrong expectation": "#ad2929",
    "Invalid fixture": "#995000",
    "Insufficient observation": "#24519a",
    "Outside standard scope": "#72532b",
    "Unresolved": "#7a3a99",
}
CHECK_FIELDS = ("source", "assertion", "fixture", "requirement", "evidence", "reason", "verdict")
REGRESSION_FIELDS = ("contract", "correctness", "usefulness", "regression", "basis")
REGRESSION_CORRECTNESS = {"Correct", "Incorrect", "Unresolved", "Not applicable"}
REGRESSION_USEFULNESS = {"Useful", "Limited", "Redundant", "Tracking only", "Unresolved"}


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def valid_test(value):
    if not nonempty(value) or "\\" in value:
        return False
    path = PurePosixPath(value)
    return path.parts and not path.is_absolute() and ".." not in path.parts and path.as_posix() == value


def known_setting(value):
    return nonempty(value) and value.strip().lower() not in {"unknown", "unverified"}


def validate_reviewer(value, path, *, requirements=False):
    if not requirements and nonempty(value):
        return  # Legacy reviewer label
    fields = {"model", "effort", "speed", "fresh_context"}
    if not requirements:
        fields.add("context_id")
    if not isinstance(value, dict) or not value or value.keys() - fields:
        raise ValueError(f"{path}: missing or invalid reviewer {'requirements' if requirements else 'metadata'}")
    for key, setting in value.items():
        if key == "fresh_context":
            if type(setting) is not bool or (requirements and not setting):
                raise ValueError(f"{path}: invalid reviewer fresh_context")
        elif not nonempty(setting) or (requirements and not known_setting(setting)):
            raise ValueError(f"{path}: invalid reviewer {key}")


def validate_model_efforts(snapshot):
    if not isinstance(snapshot, dict) or not snapshot:
        raise ValueError("audit.json requires a nonempty model_efforts mapping when supplied")
    for model, efforts in snapshot.items():
        if (not known_setting(model) or not isinstance(efforts, list) or not efforts
                or not all(known_setting(effort) for effort in efforts)):
            raise ValueError(f"audit.json: invalid model_efforts entry for {model!r}")


def reviewer_issues(manifest, records):
    required = manifest.get("reviewer_requirements", {})
    snapshot = manifest.get("model_efforts")
    contexts = {}
    issues = []
    if snapshot and not any(
        required.get("model", model) == model and ("effort" not in required or required["effort"] in efforts)
        for model, efforts in snapshot.items()
    ):
        issues.append("No model in the runner snapshot supports the requested settings")
    for test, record in records.items():
        actual = record["reviewer"]
        if not isinstance(actual, dict):
            actual = {}
        if snapshot:
            model, effort = actual.get("model"), actual.get("effort")
            if not known_setting(model) or not known_setting(effort):
                issues.append(f"{test} lacks model or effort for the runner snapshot check")
            elif effort not in snapshot.get(model, []):
                issues.append(f"{test} recorded {model} / {effort}, unsupported by the runner snapshot")
        for key, expected in required.items():
            if actual.get(key) != expected:
                issues.append(f"{test} requires {key}={expected}, recorded {actual.get(key, 'unknown')}")
        if required.get("fresh_context"):
            context = actual.get("context_id", "").strip()
            if not known_setting(context):
                issues.append(f"{test} lacks a context_id")
            elif context in contexts:
                issues.append(f"{test} shares a context_id with {contexts[context]}")
            else:
                contexts[context] = test
    return issues


def load_audit(directory):
    manifest = read_object(directory / "audit.json")
    revision = manifest.get("revision")
    tests = manifest.get("tests")
    if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", revision):
        raise ValueError("audit.json requires a full hexadecimal Git commit")
    if not nonempty(manifest.get("scope")):
        raise ValueError("audit.json requires a scope")
    if not isinstance(tests, list) or not tests or not all(valid_test(test) for test in tests):
        raise ValueError("audit.json requires a nonempty list of repository-relative test paths")
    if len(set(tests)) != len(tests):
        raise ValueError("audit.json contains duplicate test paths")
    if "reviewer_requirements" in manifest:
        validate_reviewer(manifest["reviewer_requirements"], "audit.json", requirements=True)
    if "model_efforts" in manifest:
        validate_model_efforts(manifest["model_efforts"])

    record_dir = directory / "records"
    expected = {record_dir / f"{test}.json": test for test in tests}
    unexpected = set(record_dir.rglob("*.json")) - expected.keys()
    if unexpected:
        raise ValueError(f"review records outside the inventory: {', '.join(map(str, sorted(unexpected)))}")

    records = {}
    for path, test in expected.items():
        if not path.is_file():
            continue
        record = read_object(path)
        if record.get("test") != test or record.get("revision") != revision:
            raise ValueError(f"{path}: test or revision does not match the inventory")
        validate_reviewer(record.get("reviewer"), path)
        checks = record.get("checks")
        if not isinstance(checks, list) or not checks:
            raise ValueError(f"{path}: expected at least one assertion group")
        for check in checks:
            if not isinstance(check, dict) or not all(nonempty(check.get(field)) for field in CHECK_FIELDS):
                raise ValueError(f"{path}: missing or empty assertion fields")
            if check["verdict"] not in COLORS:
                raise ValueError(f"{path}: unknown verdict {check['verdict']!r}")
            if "regression_review" in check:
                validate_regression_review(path, check)
        records[test] = record
    return manifest, records


def validate_regression_review(path, check):
    review = check["regression_review"]
    if check["verdict"] != "Outside standard scope":
        raise ValueError(f"{path}: regression review requires Outside standard scope")
    if not isinstance(review, dict) or not all(nonempty(review.get(field)) for field in REGRESSION_FIELDS):
        raise ValueError(f"{path}: missing or empty regression review fields")
    if review["correctness"] not in REGRESSION_CORRECTNESS or review["usefulness"] not in REGRESSION_USEFULNESS:
        raise ValueError(f"{path}: invalid regression correctness or usefulness verdict")


def cell(value):
    return escape(" ".join(value.split())).replace("|", "&#124;")


def badge(verdict):
    return f'<span style="color:{COLORS[verdict]}"><strong>{verdict}</strong></span>'


def render_report(manifest, records, groups, files, issues):
    report = [
        "# INET test conformance audit",
        "",
        f"Revision `{manifest['revision']}`. **{len(records)} of {len(manifest['tests'])} files reviewed.**",
        "",
        cell(manifest["scope"]),
        "",
        "![Verdict counts by assertion group](verdicts.svg)",
        "",
        "The same file can appear under multiple verdicts.",
        "",
        "| Gap verdict | Assertion groups | Files with this verdict |",
        "| --- | ---: | ---: |",
    ]
    for verdict in COLORS:
        report.append(f"| {badge(verdict)} | {groups[verdict]} | {files[verdict]} |")
    report.append(f"| **Total reviewed** | **{sum(groups.values())}** | **{len(records)}** |")
    if "reviewer_requirements" in manifest or "model_efforts" in manifest:
        report.extend(["", "## Reviewer requirements", ""])
        report.extend(f"- {key} = {cell(str(value))}" for key, value in manifest.get("reviewer_requirements", {}).items())
        if "model_efforts" in manifest:
            report.append("- Model and effort compatibility checked against the runner snapshot in audit.json.")
        else:
            report.append("- No runner snapshot supplied. Model and effort compatibility is unverified.")
        if issues:
            report.extend(["", "**Reviewer requirements unmet. Totals include the affected records.**", ""])
            report.extend(f"- {cell(issue)}" for issue in issues)
    report.extend([
        "",
        "## Assertion reviews",
        "",
        "| Test and source | What the standard says | What the test does | Fixture | Gap verdict | Reason | Evidence | Reviewer |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    outside_scope = []
    for test, record in records.items():
        reviewer = record["reviewer"]
        if isinstance(reviewer, dict):
            reviewer = ", ".join(f"{key}={value}" for key, value in reviewer.items())
        for check in record["checks"]:
            locator = f"{cell(test)}<br>{cell(check['source'])}"
            columns = [
                locator,
                *(cell(check[key]) for key in ("requirement", "assertion", "fixture")),
                badge(check["verdict"]),
                cell(check["reason"]),
                cell(check["evidence"]),
                cell(reviewer),
            ]
            report.append("| " + " | ".join(columns) + " |")
            if check["verdict"] == "Outside standard scope":
                outside_scope.append((locator, check))
    if outside_scope:
        assessed = sum("regression_review" in check for _, check in outside_scope)
        report.extend([
            "",
            "## Regression assessments outside the standard",
            "",
            f"**{assessed} of {len(outside_scope)} outside-scope assertion groups assessed.**",
            "",
            "| Test and source | Assertion | Intended contract | Correctness | Usefulness | Regression covered | Basis |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ])
        for locator, check in outside_scope:
            review = check.get("regression_review")
            details = [cell(review[field]) for field in REGRESSION_FIELDS] if review else ["", "Not assessed", "Not assessed", "", ""]
            report.append("| " + " | ".join([locator, cell(check["assertion"]), *details]) + " |")
    pending = [test for test in manifest["tests"] if test not in records]
    if pending:
        report.extend(["", "## Pending files", ""])
        report.extend(f"- {cell(test)}" for test in pending)
    return "\n".join(report) + "\n"


def render_chart(groups):
    largest = max(1, max(groups.values(), default=0))
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="250" viewBox="0 0 760 250" role="img" aria-labelledby="title">',
        '<title id="title">Assertion groups by conformance verdict</title>',
        '<rect width="760" height="250" fill="white"/>',
        '<g font-family="sans-serif" font-size="14" fill="#222">',
        '<text x="20" y="24" font-weight="bold">Assertion groups by verdict</text>',
    ]
    for index, (verdict, color) in enumerate(COLORS.items()):
        y = 40 + index * 33
        width = 490 * groups[verdict] / largest
        svg.extend([
            f'<text x="192" y="{y + 15}" text-anchor="end">{escape(verdict)}</text>',
            f'<rect x="205" y="{y}" width="{width:.2f}" height="20" fill="{color}"/>',
            f'<text x="{213 + width:.2f}" y="{y + 15}">{groups[verdict]}</text>',
        ])
    return "\n".join([*svg, "</g></svg>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--require-complete", action="store_true", help="require every file record")
    parser.add_argument("--strict", action="store_true", help="require complete records, reviewer requirements and outside-scope assessments")
    args = parser.parse_args()
    try:
        manifest, records = load_audit(args.directory)
        issues = reviewer_issues(manifest, records)
        groups = Counter()
        files = Counter()
        for record in records.values():
            verdicts = [check["verdict"] for check in record["checks"]]
            groups.update(verdicts)
            files.update(set(verdicts))
        (args.directory / "verdicts.svg").write_text(render_chart(groups), encoding="utf-8")
        (args.directory / "report.md").write_text(render_report(manifest, records, groups, files, issues), encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Audit report error: {error}\n")
    print(f"{len(records)} of {len(manifest['tests'])} files reviewed, {sum(groups.values())} assertion groups.")
    if args.strict and issues:
        print("Unmet reviewer requirements:\n" + "\n".join(issues), file=sys.stderr)
        return 1
    if (args.require_complete or args.strict) and len(records) != len(manifest["tests"]):
        print("Audit still has pending files.", file=sys.stderr)
        return 1
    if args.strict:
        missing = [f"{test} {check['source']}" for test, record in records.items()
                   for check in record["checks"]
                   if check["verdict"] == "Outside standard scope" and "regression_review" not in check]
        if missing:
            print("Missing regression assessments for " + ", ".join(missing), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
