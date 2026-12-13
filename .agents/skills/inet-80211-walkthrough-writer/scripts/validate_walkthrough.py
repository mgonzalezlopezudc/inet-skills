#!/usr/bin/env python3
"""Validate the structure of an INET IEEE 802.11 walkthrough."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


AUTHOR_SECTION = re.compile(r"^##[ \t]+\[author\][ \t]+(.+)$", re.M | re.I)
OWNERSHIP_PREFIX = re.compile(r"^\[(author|script)\]\s+", re.IGNORECASE)
SESSION_ID = re.compile(r"^\d{8}T\d{6}Z$")
SCRIPT_SESSIONS_BEGIN = "<!-- BEGIN SCRIPT RESULTS SESSIONS -->"
SCRIPT_SESSIONS_END = "<!-- END SCRIPT RESULTS SESSIONS -->"
GENERATED_BLOCK = re.compile(
    r"<!--\s*BEGIN GENERATED:[^>]*-->(.*?)<!--\s*END GENERATED:[^>]*-->", re.I | re.S
)
PLOT = re.compile(r"!\[[^\]]+\]\([^)]+\.(?:png|svg|pdf)\)", re.I)

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/walkthrough-template.md"


def unresolved_placeholders(text: str) -> list[str]:
    template = TEMPLATE.read_text(encoding="utf-8")
    tokens = set(re.findall(r"<[^!<>][^<>]*>", template))
    normalized = " ".join(text.split()).casefold()
    missing = [token for token in sorted(tokens) if " ".join(token.split()).casefold() in normalized]
    if re.search(r"\bTODO\b", text, re.IGNORECASE):
        missing.append("TODO")
    return missing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check an INET IEEE 802.11 walkthrough contract."
    )
    parser.add_argument("walkthrough", type=Path)
    parser.add_argument(
        "--allow-placeholders",
        action="store_true",
        help="Allow template placeholders while still checking structure.",
    )
    parser.add_argument(
        "--require-analysis-visuals",
        action="store_true",
        help=(
            "Require a compact table and a plot or explicit no-plot rationale "
            "inside both analysis sections; otherwise report migration warnings"
        ),
    )
    return parser.parse_args()


def section_label(heading: str) -> str:
    return " ".join(re.sub(r"[`*_]", "", heading).split()).lower()


def validate_required_sections(text: str) -> list[str]:
    template = TEMPLATE.read_text(encoding="utf-8")
    headings = [section_label(name) for name in AUTHOR_SECTION.findall(text)]
    return [f"expected exactly one author section: {name}"
            for name in AUTHOR_SECTION.findall(template) if headings.count(section_label(name)) != 1]


def validate_heading_ownership(text: str) -> list[str]:
    errors: list[str] = []
    generated = None
    for line_number, line in enumerate(text.splitlines(), start=1):
        if re.search(r"<!--\s*(?:BEGIN|END) GENERATED:", line, re.IGNORECASE):
            marker = re.fullmatch(r"<!--\s*(BEGIN|END) GENERATED:\s*([^<>]+?)\s*-->", line.strip(), re.I)
            if not marker or not marker[2].strip():
                errors.append(f"line {line_number}: invalid generated marker")
            elif marker[1].upper() == "BEGIN":
                if generated is not None:
                    errors.append(f"line {line_number}: nested generated block")
                generated = marker[2]
            elif generated != marker[2]:
                errors.append(f"line {line_number}: unmatched generated end {marker[2]}")
            else:
                generated = None
            continue
        match = re.match(r"^(#{2,6})\s+(.+?)\s*$", line)
        if match is None:
            continue
        owner = OWNERSHIP_PREFIX.match(match.group(2))
        if owner is None:
            errors.append(
                f"line {line_number}: section heading has no "
                "[author] or [script] prefix"
            )
            continue
        expected = "script" if generated else "author"
        if owner.group(1).lower() != expected:
            errors.append(
                f"line {line_number}: [{owner.group(1).lower()}] heading "
                f"is {'inside' if generated else 'outside'} a generated block; "
                f"expected [{expected}]"
            )
    if generated is not None:
        errors.append(f"unclosed generated block: {generated}")
    return errors


def _valid_session_value(value: str, *, allow_not_recorded: bool) -> bool:
    values = [item.strip() for item in value.split(",")]
    allowed = {"NOT RUN"}
    if allow_not_recorded:
        allowed.add("NOT RECORDED")
    return value.strip() in allowed or all(SESSION_ID.fullmatch(item) for item in values)


def validate_session_ledger(text: str) -> list[str]:
    errors: list[str] = []
    first_section = re.search(r"^##\s+", text, re.MULTILINE)
    top = text[:first_section.start()] if first_section else text
    if any(text.count(marker) != 1 or marker not in top.splitlines()
           for marker in (SCRIPT_SESSIONS_BEGIN, SCRIPT_SESSIONS_END)):
        errors.append(
            "top script results-session ledger is missing or malformed"
        )
        return errors
    begin = top.index(SCRIPT_SESSIONS_BEGIN)
    end = top.index(SCRIPT_SESSIONS_END)
    if end < begin:
        return ["script results-session ledger ends before it begins"]
    if not re.fullmatch(r"# [^\n]+", top[:begin].strip()):
        errors.append("place the script results-session ledger immediately below the title")
    block = top[begin:end]
    script_label = "`[script]` results sessions:"
    if block.splitlines().count(script_label) != 1 or text.count(script_label) != 1:
        errors.append("expected exactly one script results-session label inside the ledger")
    for family in ("Scalar/vector", "PCAP"):
        entries = re.findall(rf"^- {re.escape(family)}:(.*)$", block, re.MULTILINE)
        if len(entries) != 1:
            errors.append(f"script results-session ledger requires exactly one {family} entry")
            continue
        match = re.fullmatch(r"\s+`([^`]+)`\s*", entries[0])
        if not match or not _valid_session_value(
            match.group(1), allow_not_recorded=False
        ):
            errors.append(f"script {family} results-session value is invalid: {entries[0].strip()}")
    author_pattern = r"^`\[author\]` results sessions:(.*)$"
    authors = re.findall(author_pattern, top[end:], re.MULTILINE)
    if len(authors) != 1 or len(re.findall(author_pattern, text, re.MULTILINE)) != 1:
        errors.append("expected one author results-session line after the script ledger")
    else:
        author = authors[0].strip()
        if not re.fullmatch(r"`[^`]+`(?:,\s*`[^`]+`)*\.", author) or not _valid_session_value(
            author.replace("`", "").removesuffix("."), allow_not_recorded=True
        ):
            errors.append(
                "author results-session line must contain session IDs, "
                "NOT RUN, or NOT RECORDED"
            )
    return errors


def section_body(text: str, label: str) -> str | None:
    headings = list(AUTHOR_SECTION.finditer(text))
    selected_index = next(
        (
            index
            for index, heading in enumerate(headings)
            if section_label(heading.group(1)) == label.lower()
        ),
        None,
    )
    if selected_index is None:
        return None
    heading = headings[selected_index]
    end = (
        headings[selected_index + 1].start()
        if selected_index + 1 < len(headings)
        else len(text)
    )
    return text[heading.end():end]


def markdown_tables(text: str):
    """Yield the header and data rows of each pipe-delimited table."""
    for block in re.findall(r"(?:^\|.*\|[ \t]*(?:\n|$))+", text, re.MULTILINE):
        rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line.rstrip()[1:-1])]
                for line in block.splitlines()]
        if (len(rows) >= 2 and len(rows[0]) == len(rows[1]) >= 2
                and all(re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1])):
            yield rows[0], rows[2:]


def has_markdown_table(text: str) -> bool:
    return any(len(row) == len(header) and any(row)
               for header, rows in markdown_tables(text) for row in rows)


def validate_claims(text: str) -> list[str]:
    errors = []
    found = False
    required = ("claim", "status", "script-generated evidence", "runs/seeds", "scope or gap")
    for header, rows in markdown_tables(text):
        columns = [cell.strip("*`").lower() for cell in header]
        if "claim" not in columns or "status" not in columns:
            continue
        missing = [name for name in required if columns.count(name) != 1]
        if missing:
            errors.append("Evidence status: missing or duplicate columns: " + ", ".join(missing))
            continue
        indices = [columns.index(name) for name in required]
        claim, status = indices[:2]
        for row in rows:
            found = True
            if len(row) != len(header) or not all(row[i] for i in indices):
                errors.append("Evidence status: empty required field or malformed row")
            elif row[status] not in {"`PASS`", "`FAIL`", "`INCONCLUSIVE`", "`NOT RUN`"}:
                errors.append(f"Evidence status: invalid status for {row[claim]}")
    if not found and not errors:
        errors.append("Evidence status: expected a populated evidence table")
    return errors


def has_plot_or_rationale(text: str) -> bool:
    if PLOT.search(text):
        return True
    return bool(
        re.search(
            r"\b(?:no plot|plot omitted|no figure|figure omitted)\s*:\s*\S",
            text,
            re.IGNORECASE,
        )
        or re.search(
            r"\b(?:no plot|plot omitted|no figure|figure omitted)\b"
            r"(?:(?!\n\n).)*(?:because|reason|not useful|not meaningful|"
            r"would not|cannot)",
            text,
            re.IGNORECASE | re.DOTALL,
        )
    )


def strip_generated_blocks(text: str) -> str:
    """Remove script-owned generated blocks from authored-content checks."""
    return GENERATED_BLOCK.sub("", text)


def validate_analysis_ownership(text: str) -> list[str]:
    """Reject author-created analysis presentations and direct substitutes."""
    errors: list[str] = []
    for label in (
        "Scalar and vector analysis",
        "PCAP statistics",
        "Frame exchange analysis",
    ):
        body = section_body(text, label)
        if body is None:
            continue
        authored = strip_generated_blocks(body)
        if has_markdown_table(authored):
            errors.append(
                f"{label}: analysis tables must be generated by the "
                "802.11 analysis scripts"
            )
        if PLOT.search(authored):
            errors.append(
                f"{label}: analysis plots must be generated by the "
                "802.11 analysis scripts"
            )
        if re.search(r"\bopp_scavetool\b", authored, re.IGNORECASE):
            errors.append(
                f"{label}: use the shared 802.11 analyzer, not opp_scavetool"
            )
        if re.search(
            r"^\s*tshark(?:\s|$)",
            authored,
            re.IGNORECASE | re.MULTILINE,
        ):
            errors.append(
                f"{label}: use the shared 802.11 analyzer, not a direct "
                "TShark command"
            )
    return errors


def validate_evidence_sections(text: str, allow_placeholders: bool = False) -> list[str]:
    errors = []
    status = section_body(text, "Evidence status") or ""
    errors.extend(validate_claims(status))
    if not allow_placeholders:
        exchange = section_body(text, "Frame exchange analysis") or ""
        if not any(has_markdown_table(block) or PLOT.search(block)
                   for block in GENERATED_BLOCK.findall(exchange)):
            errors.append("Frame exchange analysis: missing generated timeline or table")
        reproduction = section_body(text, "Reproduction") or ""
        commands = re.findall(r"^```(?:sh|bash)[ \t]*\n(.*?)^```[ \t]*$", reproduction, re.M | re.S)
        if not any(block.strip() for block in commands):
            errors.append("Reproduction: no reproducible shell command block found")
        for label in ("Scalar and vector analysis", "PCAP statistics",
                      "Frame exchange analysis", "Cross-layer findings and verdict"):
            authored = strip_generated_blocks(section_body(text, label) or "")
            if not re.sub(r"<!--.*?-->", "", authored, flags=re.DOTALL).strip():
                errors.append(f"{label}: missing authored explanation")
    return errors


def main() -> int:
    args = parse_args()
    path = args.walkthrough
    if not path.is_file():
        print(f"ERROR: walkthrough does not exist: {path}")
        return 2

    text = path.read_text(encoding="utf-8")

    errors: list[str] = []
    warnings: list[str] = []

    errors.extend(validate_heading_ownership(text))
    errors.extend(validate_session_ledger(text))
    errors.extend(validate_analysis_ownership(text))

    errors.extend(validate_required_sections(text))

    if not args.allow_placeholders:
        for token in unresolved_placeholders(text):
            errors.append(f"unresolved placeholder: {token}")

    errors.extend(validate_evidence_sections(text, args.allow_placeholders))
    if not args.allow_placeholders:
        if not re.search(r"\.(?:sca|vec)\b", text, re.IGNORECASE):
            errors.append("no .sca or .vec artifact named")
        if not re.search(r"\.(?:pcap|pcapng)\b", text, re.IGNORECASE):
            errors.append("no PCAP artifact named")
    if re.search(r"(?:\]\(|\s)/home/", text):
        errors.append("absolute /home path found; use relative paths")

    for label in ("Scalar and vector analysis", "PCAP statistics"):
        body = section_body(text, label)
        if body is None:
            continue
        section_findings: list[str] = []
        if not has_markdown_table(body):
            section_findings.append(
                f"{label}: no compact Markdown table found in section"
            )
        if not has_plot_or_rationale(body):
            section_findings.append(
                f"{label}: include a plot in the section or an explicit "
                "no-plot rationale"
            )
        (errors if args.require_analysis_visuals else warnings).extend(
            section_findings
        )
        if re.search(
            r"!\[[^\]]+\]\([^)]+\.png\)", body, re.IGNORECASE
        ) and not re.search(r"\.png\.json\b", body, re.IGNORECASE):
            warnings.append(
                f"{label}: PNG figure has no provenance sidecar reference"
            )

    if not re.search(r"\b(?:run|runs)\b", text, re.IGNORECASE):
        warnings.append("run coverage is not stated")
    if not re.search(r"\bseed", text, re.IGNORECASE):
        warnings.append("seed policy is not stated")
    if not re.search(r"\b(?:warm-?up|measurement window|time window)\b",
                     text, re.IGNORECASE):
        warnings.append("warm-up or measurement-window policy is not stated")
    if not re.search(r"\b(?:capture point|observation point|captures? observe|"
                     r"captured at)\b",
                     text, re.IGNORECASE):
        warnings.append("PCAP capture/observation point is not stated")
    if not re.search(r"\b(?:direct observations?|derived measurements?|"
                     r"inferences?)\b",
                     text, re.IGNORECASE):
        warnings.append("evidence basis is not labeled")

    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARNING: {message}")

    if errors:
        print(
            f"FAILED: {path} has {len(errors)} error(s) "
            f"and {len(warnings)} warning(s)."
        )
        return 1

    print(f"PASS: {path} has 0 errors and {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
