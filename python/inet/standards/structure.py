"""Contextual structural analysis for extracted standards pages.

Detection in this module is intentionally permissive.  Every detected candidate is
retained as a source occurrence and then classified using page and document context.
Only canonical occurrences become :class:`StandardNode` values.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from enum import Enum
from typing import Iterable

try:
    from .model import (
        HeadingCandidate,
        NodeKind,
        OccurrenceClassification,
        SourceOccurrence,
        SourceSpan,
        StandardDocument,
        StandardNode,
        canonical_node_id,
    )
except ImportError:
    from model import (
        HeadingCandidate,
        NodeKind,
        OccurrenceClassification,
        SourceOccurrence,
        SourceSpan,
        StandardDocument,
        StandardNode,
        canonical_node_id,
    )


TABLE_FIGURE_RE = re.compile(
    r"^(?P<indent>\s*)(?P<kind>Table|Figure)\s+"
    r"(?P<label>(?:[A-Z]{1,2}|\d+)-\d+[A-Za-z]?)"
    r"(?P<separator>[\u2013\u2014-]|\s{2,})(?P<title>.*\S)\s*$"
)
CAPTION_COLUMN_RE = re.compile(
    r"(?<!\S)(?:Table|Figure)\s+(?:[A-Z]{1,2}|\d+)-\d+[A-Za-z]?[\u2013\u2014-]"
)
NESTED_CLAUSE_RE = re.compile(
    r"^(?P<indent>\s*)(?P<label>(?:\d{1,2}|[A-Z]{1,2})(?:\.\d+){1,8})"
    r"(?P<separator>\s+)(?P<title>.*\S)\s*$"
)
TOP_LEVEL_CLAUSE_RE = re.compile(
    r"^(?P<indent>\s*)(?P<label>\d{1,2})\."
    r"(?P<separator>\s+)(?P<title>.*\S)\s*$"
)
ANNEX_RE = re.compile(r"^(?P<indent>\s*)Annex\s+(?P<label>[A-Z]{1,2})\s*$")
ETSI_CAPTION_RE = re.compile(
    r"^\s*(?P<kind>Table|Figure)\s+(?P<label>(?:[A-Z]\.)?\d+):[ \t]+(?P<title>\S.*)$"
)
ETSI_CLAUSE_RE = re.compile(
    r"^ {0,5}(?P<label>(?:\d{1,2}|[A-Z](?=\.\d))(?:\.\d+)*)"
    r"[ \t]{2,}(?P<title>[A-Z]\S*(?:[ \t]{1,2}\S+)*)\s*$"
)
ETSI_ANNEX_RE = re.compile(
    r"^ *Annex +(?P<label>[A-Z]) +\((?:normative|informative)\):[ \t]*(?P<title>.*)$"
)
ETSI_BIBLIOGRAPHY_RE = re.compile(
    r"^ +\[(?P<label>(?:i\.)?\d+)\][ \t]{2,}(?P<title>\S.*)$"
)
ETSI_EQUATION_RE = re.compile(r"[ \t]{8,}\((?P<label>\d+)\)[ \t]*$")
FLEXRAY_HEADING_RE = re.compile(
    r"^\s*(?:chapter\s+(?P<chapter>\d+)|appendix\s+(?P<appendix>[A-Z])"
    r"|(?P<section>\d+(?:\.\d+)*|[A-Z](?:\.\d+)+))"
    r"(?:\s+(?P<title>\S.*))?\s*$", re.IGNORECASE,
)
FLEXRAY_CONTENTS_PAGE_RE = re.compile(r"\.{4,}\s*(?P<page>\d+)\s*$")
FLEXRAY_OBJECT_LABEL_PATTERN = r"(?:[A-Z0-9]+-)?\d+[A-Za-z]?"
FLEXRAY_CAPTION_RE = re.compile(
    rf"^\s*(?P<kind>Table|Figure)\s+(?P<label>{FLEXRAY_OBJECT_LABEL_PATTERN}):\s+(?P<title>\S.*)$"
)
# The EPL glossary labels its table without a colon. Other unpunctuated mentions
# of numbered objects are usually prose references rather than captions.
FLEXRAY_EPL_GLOSSARY_RE = re.compile(r"^\s*(?P<kind>Table)\s+(?P<label>G-1)\s+(?P<title>Glossary\.)\s*$")
FLEXRAY_BIBLIOGRAPHY_RE = re.compile(
    r"^\s*\[(?P<label>[A-Za-z0-9-]+)\]\s+(?P<title>\S.*)$"
)
ISO_CLAUSE_RE = re.compile(r"^\s*(\d+(?:\.\d+)*|[A-Z](?:\.\d+)+)[ \t]+(\S.*)$")
INLINE_ANNEX_RE = re.compile(r"^\s*Annex ([A-Z]) +\((?:normative|informative)\)\s+(\S.*)$")
ISO_CAPTION_RE = re.compile(r"^\s*(Table|Figure) ((?:[A-Z]\.)?\d+)\s+—\s+(\S.*)$")
ISO_FORMULA_RE = re.compile(r"(?<=\S)[ \t]{12,}\(((?:[A-Z]\.)?\d+)\)$")
ISO_TERM_NUMBER_RE = re.compile(r"^\s*(3\.\d+)\s*$")
ISO_SUBCLAUSE_RE = re.compile(
    r"^ *(\d+(?:\.\d+){2,}|[A-Z](?:\.\d+)+) {1,6}([A-Z].*)$"
)
ISO_PRINTED_PAGE_OFFSET = 7
ITU_SECTION_NUMBER = r"\d+(?:\.\d+)*"
ITU_CLAUSE_LABEL = rf"A[1-9]-{ITU_SECTION_NUMBER}"
ITU_CLAUSE_RE = re.compile(rf"^({ITU_CLAUSE_LABEL})(?![.\d])[ \t]*([A-Z].*)$")
ITU_ANNEX_RE = re.compile(r"^[ \t]+Annex ([1-8])[ \t]*$")
ITU_CAPTION_RE = re.compile(
    r"^[ \t]*(TABLE|FIGURE) +(\d+)(?: +\d+)?(?: +(\((?:cont\.|end)\)))?[ \t]*$"
)
ITU_PROSE_PARAGRAPH_RE = re.compile(r"(?:\n[ \t]*\n|\f)(?P<first_line>[A-Z][^\n\f]*)")
ITU_FIGURE_STEP_RE = re.compile(r"Step \d+:")
INDEX_LEADER_RE = re.compile(r"\.{4,}\s*\d+\s*$")
CONTINUED_RE = re.compile(r"\(continued\)\s*$", re.IGNORECASE)
MEASUREMENT_TITLE_RE = re.compile(
    r"^(?:\([^)]*\)\s*)?(?:GHz|MHz|kHz|Hz|THz|dB(?:m|i)?|Mb/s|Gb/s|kb/s|"
    r"[kMG]?symbol/s|ms|[\u00b5\u03bc]s|ns|ps|TU|V|mV|A|mA|W|mW|m|cm|mm)(?![-\w])",
    re.IGNORECASE,
)
PAGE_HEADER_RE = re.compile(
    r"^(?:IEEE Std |IEEE Standard for |Part 11:|Copyright|Authorized licensed use)",
    re.IGNORECASE,
)
REFERENCE_CONTINUATION_RE = re.compile(
    r"^(?:and|or|to|through|is|are|was|were|has|have|provides?|specifies?|"
    r"using|used|for|from|with|where|when|which|that|of|in|on|as|except)\b"
    r"|^Case [A-Z](?:[).]|\s+\()|^[\[(]|^[\u00d7\u00f7=<>]"
)
CALCULATION_TITLE_RE = re.compile(r"^(?:\d+(?:[ .]\d+)*\s*)?[\u00d7\u00f7\uf0b4=<>]")


class PageRegion(str, Enum):
    BODY = "body"
    INDEX = "index"


class DiagnosticSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class StructureDiagnostic:
    code: str
    severity: DiagnosticSeverity
    message: str
    document_id: str
    node_id: str | None = None
    span: SourceSpan | None = None

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "document_id": self.document_id,
            "node_id": self.node_id,
            "span": self.span.to_dict() if self.span is not None else None,
        }


@dataclass(frozen=True)
class DetectedHeading:
    candidate: HeadingCandidate
    page_region: PageRegion
    line_number: int
    separator_width: int
    explicit_continuation: bool
    index_evidence: bool
    separate_paragraph: bool = False
    annex_marker: bool = False
    caption_end: int | None = None
    body_heading: bool = False


@dataclass(frozen=True)
class StructureAnalysis:
    document: StandardDocument
    text: str
    detected: tuple[DetectedHeading, ...]
    occurrences: tuple[SourceOccurrence, ...]
    nodes: tuple[StandardNode, ...]
    diagnostics: tuple[StructureDiagnostic, ...]

    @property
    def classification_counts(self) -> dict[str, int]:
        counts = Counter(occurrence.classification.value for occurrence in self.occurrences)
        return dict(sorted(counts.items()))


@dataclass(frozen=True)
class _Page:
    number: int
    text: str
    start_offset: int
    end_offset: int
    region: PageRegion


@dataclass(frozen=True)
class _Line:
    page: _Page
    number: int
    text: str
    start_offset: int
    index_evidence: bool


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _index_line(lines: list[str], index: int) -> bool:
    if INDEX_LEADER_RE.search(lines[index]):
        return True
    # Long table and figure titles commonly wrap before the dotted leader.
    return any(
        INDEX_LEADER_RE.search(lines[next_index])
        for next_index in range(index + 1, min(index + 3, len(lines)))
    )


def _page_region(lines: list[str]) -> PageRegion:
    index_lines = sum(bool(INDEX_LEADER_RE.search(line)) for line in lines)
    normalized = {" ".join(line.lower().split()) for line in lines if line.strip()}
    explicit_index_heading = bool(
        normalized.intersection(
            {"contents", "table of contents", "list of tables", "list of figures"}
        )
    )
    if explicit_index_heading or index_lines >= 2:
        return PageRegion.INDEX
    return PageRegion.BODY


def _prepare_pages(
    document: StandardDocument, pages: Iterable[tuple[int, str]]
) -> tuple[str, tuple[_Page, ...], tuple[_Line, ...]]:
    supplied = tuple(pages)
    numbers = tuple(number for number, _ in supplied)
    if not supplied:
        raise ValueError("pages must not be empty")
    if numbers != tuple(sorted(set(numbers))):
        raise ValueError("page numbers must be sorted and unique")
    if any(
        isinstance(number, bool)
        or not isinstance(number, int)
        or number <= 0
        or number > document.pdf_page_count
        for number in numbers
    ):
        raise ValueError("page numbers must be positive and within the document")
    if document.extracted_pdf_pages is not None and numbers != document.extracted_pdf_pages:
        raise ValueError("supplied pages must match document.extracted_pdf_pages")
    if any(not isinstance(text, str) for _, text in supplied):
        raise TypeError("page text must be a string")

    text_parts: list[str] = []
    page_records: list[_Page] = []
    line_records: list[_Line] = []
    offset = 0
    for page_index, (number, page_text) in enumerate(supplied):
        if page_index:
            text_parts.append("\f")
            offset += 1
        start_offset = offset
        text_parts.append(page_text)
        lines = page_text.splitlines(keepends=True)
        plain_lines = [line.rstrip("\r\n") for line in lines]
        page = _Page(
            number=number,
            text=page_text,
            start_offset=start_offset,
            end_offset=start_offset + len(page_text),
            region=_page_region(plain_lines),
        )
        page_records.append(page)
        line_offset = start_offset
        for line_number, line in enumerate(lines, 1):
            plain_line = line.rstrip("\r\n")
            captions = tuple(CAPTION_COLUMN_RE.finditer(plain_line))
            columns = [0]
            if len(captions) > 1 and not plain_line[:captions[0].start()].strip():
                columns.extend(match.start() for match in captions[1:])
            for column, end in zip(columns, columns[1:] + [len(plain_line)]):
                line_records.append(
                    _Line(
                        page=page,
                        number=line_number,
                        text=plain_line[column:end],
                        start_offset=line_offset + column,
                        index_evidence=_index_line(plain_lines, line_number - 1),
                    )
                )
            line_offset += len(line)
        # splitlines() produces no record for a non-newline empty page, which is fine.
        offset += len(page_text)
    return "".join(text_parts), tuple(page_records), tuple(line_records)


def _clean_title(title: str) -> str:
    title = INDEX_LEADER_RE.sub("", title)
    return " ".join(title.split())


def _annex_title(lines: tuple[_Line, ...], index: int, label: str) -> str:
    page = lines[index].page
    for following in lines[index + 1 : index + 7]:
        if following.page != page:
            break
        text = following.text.strip()
        if not text or re.fullmatch(r"\((?:normative|informative)\)", text, re.IGNORECASE):
            continue
        if PAGE_HEADER_RE.match(text) or NESTED_CLAUSE_RE.match(following.text):
            break
        return _clean_title(text)
    return f"Annex {label}"


def _candidate_from_line(
    document: StandardDocument,
    lines: tuple[_Line, ...],
    index: int,
) -> DetectedHeading | None:
    line = lines[index]
    if document.document_id == "anep-87-a-v2":
        return _janus_heading(document, lines, index)
    if document.document_id.startswith("etsi-"):
        return _etsi_candidate_from_line(document, lines, index)
    if document.document_id.startswith("itu-r-"):
        return _itu_candidate_from_line(document, lines, index)
    ieee_bridge = re.match(r"ieee8021[a-z]", document.document_id)
    if ieee_bridge and (annex := INLINE_ANNEX_RE.match(line.text)):
        # The inline title precedes a repeated title that can carry a footnote.
        return _layout_heading(
            document, line, NodeKind.CLAUSE, annex[1], _clean_title(annex[2]),
            annex=True, index_evidence=line.index_evidence or line.page.region == PageRegion.INDEX,
        )
    if document.document_id == "ieee8021cbdb-2021":
        # Inserted YANG clauses keep their letter suffix in the amendment.
        inserted = re.match(r"^\s*(12(?:\.\d+)+a) (\S.*)$", line.text)
        if inserted:
            return _layout_heading(
                document, line, NodeKind.CLAUSE, inserted[1], _clean_title(inserted[2]),
                index_evidence=line.index_evidence or line.page.region == PageRegion.INDEX,
            )
    match = TABLE_FIGURE_RE.match(line.text)
    kind: NodeKind
    label: str
    title: str
    separator: str
    if match:
        kind = NodeKind.TABLE if match.group("kind") == "Table" else NodeKind.FIGURE
        label = match.group("label")
        title = _clean_title(match.group("title"))
        separator = match.group("separator")
    else:
        match = NESTED_CLAUSE_RE.match(line.text)
        if match:
            kind = NodeKind.CLAUSE
            label = match.group("label")
            title = _clean_title(match.group("title"))
            separator = match.group("separator")
        else:
            match = TOP_LEVEL_CLAUSE_RE.match(line.text)
            if match:
                kind = NodeKind.CLAUSE
                label = match.group("label")
                title = _clean_title(match.group("title"))
                separator = match.group("separator")
            else:
                match = ANNEX_RE.match(line.text)
                if not match:
                    return None
                kind = NodeKind.CLAUSE
                label = match.group("label")
                title = _annex_title(lines, index, label)
                separator = " "

    following = lines[index + 1] if index + 1 < len(lines) else None
    preceding = lines[index - 1] if index else None
    following_text = (
        following.text.strip() if following is not None and following.page == line.page else ""
    )
    next_nonempty = next(
        (item.text.strip() for item in lines[index + 1:index + 5]
         if item.page == line.page and item.text.strip()),
        "",
    )
    if kind == NodeKind.CLAUSE and re.fullmatch(
        r"\([^()]+\)(?:\s+\(continued\))?", following_text, re.IGNORECASE
    ) and not re.fullmatch(r"\((?:normative|informative)\)", following_text, re.IGNORECASE):
        title = f"{title} {following_text}"
    separate_paragraph = (
        not line.text[:1].isspace()
        and (preceding is None or preceding.page != line.page or not preceding.text.strip())
        and not following_text
    )
    raw_heading = line.text.strip()
    leading = len(line.text) - len(line.text.lstrip())
    # The 802.1 body column includes lowercase fields (gPTP, tsnStreamId)
    # and state variables. Wrapped references lack the preceding blank line.
    numbered_field = "." in label and not label.startswith("0.") and (
        separator == " " or title.startswith("resetStateTree(")
    )
    body_heading = bool(
        ieee_bridge and kind == NodeKind.CLAUSE and leading == 10
        and preceding and not preceding.text.strip()
        and not REFERENCE_CONTINUATION_RE.match(title)
        and (numbered_field or title == "Reserved for future use")
    )
    trailing = len(line.text.rstrip())
    start_offset = line.start_offset + leading
    end_offset = line.start_offset + trailing
    span = SourceSpan(
        document_id=document.document_id,
        pdf_page_start=line.page.number,
        pdf_page_end=line.page.number,
        start_offset=start_offset,
        end_offset=end_offset,
        text_sha256=_sha256(raw_heading),
    )
    index_evidence = line.page.region == PageRegion.INDEX or line.index_evidence
    separator_width = len(separator) if separator.isspace() else 1
    confidence = 0.9
    if kind == NodeKind.CLAUSE:
        confidence = 0.96 if "." not in label else 0.92
    if index_evidence:
        confidence = min(confidence, 0.65)
    if kind == NodeKind.CLAUSE and MEASUREMENT_TITLE_RE.match(title):
        confidence = 0.05
    elif separator_width > 4:
        confidence = min(confidence, 0.2)
    return DetectedHeading(
        candidate=HeadingCandidate(
            kind=kind,
            label=label,
            title=title,
            raw_heading=raw_heading,
            span=span,
            confidence=confidence,
        ),
        page_region=line.page.region,
        line_number=line.number,
        separator_width=separator_width,
        explicit_continuation=bool(CONTINUED_RE.search(title)),
        index_evidence=index_evidence,
        separate_paragraph=separate_paragraph,
        body_heading=body_heading,
        annex_marker=bool(re.fullmatch(
            r"\((?:normative|informative)\)", next_nonempty, re.IGNORECASE
        )),
    )


def _etsi_candidate_from_line(
    document: StandardDocument, lines: tuple[_Line, ...], index: int
) -> DetectedHeading | None:
    line = lines[index]
    annex = False
    for pattern, kind in (
        (ETSI_CAPTION_RE, NodeKind.TABLE),
        (ETSI_ANNEX_RE, NodeKind.CLAUSE),
        (ETSI_CLAUSE_RE, NodeKind.CLAUSE),
        (ETSI_BIBLIOGRAPHY_RE, NodeKind.BIBLIOGRAPHY),
        (ETSI_EQUATION_RE, NodeKind.EQUATION),
    ):
        match = pattern.search(line.text)
        if match is None:
            continue
        label = match.group("label")
        if pattern == ETSI_CAPTION_RE and match.group("kind") == "Figure":
            kind = NodeKind.FIGURE
        if kind == NodeKind.EQUATION:
            # The extraction is a locator. The formula can straddle the label line.
            title = f"Equation {label}"
        else:
            raw_title = match.group("title")
            following = lines[index + 1] if index + 1 < len(lines) else None
            if (
                raw_title and kind in {NodeKind.CLAUSE, NodeKind.TABLE, NodeKind.FIGURE}
                and following is not None and following.page == line.page
                and len(following.text) - len(following.text.lstrip()) == match.start("title")
                and not INDEX_LEADER_RE.search(following.text)
            ):
                raw_title += " " + following.text.strip()
            title = _clean_title(raw_title)
        if pattern == ETSI_ANNEX_RE:
            annex = True
            title = title or _annex_title(lines, index, label)
        break
    else:
        return None

    raw_heading = line.text.strip()
    start = line.start_offset + len(line.text) - len(line.text.lstrip())
    span = SourceSpan(
        document_id=document.document_id,
        pdf_page_start=line.page.number,
        pdf_page_end=line.page.number,
        start_offset=start,
        end_offset=start + len(raw_heading),
        text_sha256=_sha256(raw_heading),
    )
    index_evidence = line.page.region == PageRegion.INDEX or INDEX_LEADER_RE.search(line.text)
    return DetectedHeading(
        candidate=HeadingCandidate(
            kind=kind, label=label, title=title, raw_heading=raw_heading,
            span=span, confidence=0.65 if index_evidence else 0.9,
        ),
        page_region=line.page.region,
        line_number=line.number,
        separator_width=1,
        explicit_continuation=bool(CONTINUED_RE.search(title)),
        index_evidence=bool(index_evidence),
        separate_paragraph=True,
        annex_marker=annex,
    )


def _flexray_label(match: re.Match) -> str:
    return (match.group("chapter") or match.group("appendix") or match.group("section")).upper()


def _flexray_contents(contents_pages: Iterable[tuple[int, str]]) -> dict[tuple[str, int], str]:
    contents = {}
    for _, text in contents_pages:
        label = None
        title_lines = []
        for line in text.splitlines():
            page_number = FLEXRAY_CONTENTS_PAGE_RE.search(line)
            heading = line[:page_number.start()] if page_number else line
            if match := FLEXRAY_HEADING_RE.fullmatch(heading):
                label = _flexray_label(match)
                title_lines = [match.group("title") or ""]
            elif label and heading.strip():
                title_lines.append(heading)
            if page_number and label:
                contents[label, int(page_number.group("page"))] = _clean_title(" ".join(title_lines))
                label = None
    return contents


def _layout_heading(
    document: StandardDocument, line: _Line, kind: NodeKind, label: str, title: str,
    *, continued: bool = False, annex: bool = False, index_evidence: bool = False,
    caption_end: int | None = None,
) -> DetectedHeading:
    raw_heading = line.text.strip()
    start = line.start_offset + len(line.text) - len(line.text.lstrip())
    return DetectedHeading(
        candidate=HeadingCandidate(
            kind=kind, label=label, title=title, raw_heading=raw_heading, confidence=0.95,
            span=SourceSpan(
                document_id=document.document_id,
                pdf_page_start=line.page.number,
                pdf_page_end=line.page.number,
                start_offset=start,
                end_offset=start + len(raw_heading),
                text_sha256=_sha256(raw_heading),
            ),
        ),
        page_region=line.page.region,
        line_number=line.number,
        separator_width=1,
        explicit_continuation=continued or bool(CONTINUED_RE.search(title)),
        index_evidence=index_evidence,
        separate_paragraph=True,
        annex_marker=annex,
        caption_end=caption_end,
    )


def _janus_heading(
    document: StandardDocument, lines: tuple[_Line, ...], index: int,
) -> DetectedHeading | None:
    line = lines[index]
    # Pages 1–12 include numbered promulgation paragraphs and the contents.
    page = line.page.number
    if page < 13:
        return None
    value = line.text.strip()
    if match := re.fullmatch(r"(?:CHAPTER ([123])|ANNEX ([A-E]))\s+([A-Z].*)", value):
        chapter, annex, title = match.groups()
        return _layout_heading(document, line, NodeKind.CLAUSE, chapter or annex, title,
                               annex=bool(annex), continued=title.endswith("(contd.)"))
    if page < 29 and (match := re.fullmatch(r"([12](?:\.\d+)+)\.?\s+([A-Z].*)", value)):
        return _layout_heading(document, line, NodeKind.CLAUSE, *match.groups())
    # Preserve the printed class and application digits under Annex D.
    if 41 <= page <= 106 and (match := re.fullmatch(r"(0\d{2})(?:\s+[-–]\s+(\d{1,2}))?\s+([A-Z].*)", value)):
        user_class, application, title = match.groups()
        label = f"D.{user_class}" + (f".{application}" if application else "")
        return _layout_heading(document, line, NodeKind.CLAUSE, label, title)
    if match := re.fullmatch(r"(Table|Figure) ([IVXL]+)(?::| -|\.)\s+(.+)", value):
        name, label, title = match.groups()
        if name == "Table" and value.startswith(f"Table {label}."):
            return None  # Sentence ending in a table citation.
        # Captions follow their objects. Leave surrounding text with the clause.
        kind = NodeKind.TABLE if name == "Table" else NodeKind.FIGURE
        end = line.start_offset + len(line.text.rstrip())
        for following in lines[index + 1:index + 3]:
            if following.page != line.page or not following.text.strip():
                break
            title += " " + following.text.strip()
            end = following.start_offset + len(following.text.rstrip())
        return _layout_heading(document, line, kind, label, title, caption_end=end)
    return None


def _iso_headings(
    document: StandardDocument, lines: tuple[_Line, ...], contents_pages: Iterable[tuple[int, str]],
) -> tuple[tuple[DetectedHeading, ...], tuple[StructureDiagnostic, ...]]:
    contents = {}
    for _, text in contents_pages:
        label = None
        title_lines = []
        for line in text.splitlines():
            page_number = INDEX_LEADER_RE.search(line)
            heading = line[:page_number.start()] if page_number else line
            heading = heading.rstrip()
            match = ISO_CLAUSE_RE.fullmatch(heading) or INLINE_ANNEX_RE.fullmatch(heading)
            if match:
                label, title = match.groups()
                title_lines = [title]
            elif label and heading.strip():
                title_lines.append(heading)
            if page_number and label:
                physical_page = int(page_number[0].lstrip(".").strip()) + ISO_PRINTED_PAGE_OFFSET
                contents[label, physical_page] = _clean_title(" ".join(title_lines)).rstrip(".")
                label = None

    detected = []
    found = set()
    contents_labels = {label for label, _ in contents}
    body_numbers = {line.page.number for line in lines if line.page.region == PageRegion.BODY}
    terms_start = next((page for label, page in contents if label == "3"), 0)
    terms_end = next((page for label, page in contents if label == "4"), 0)
    in_bibliography = False
    for index, line in enumerate(lines):
        if line.page.region == PageRegion.INDEX:
            continue
        # The Introduction occupies the last front-matter page in this edition.
        if line.page.number == ISO_PRINTED_PAGE_OFFSET and line.text.strip() == "Introduction":
            detected.append(_layout_heading(document, line, NodeKind.CLAUSE, "introduction", "Introduction"))
            continue
        match = ISO_CLAUSE_RE.fullmatch(line.text)
        annex = ANNEX_RE.fullmatch(line.text)
        if match or annex:
            label = annex["label"] if annex else match[1]
            key = label, line.page.number
            if title := contents.get(key):
                actual = _clean_title(match[2]) if match else ""
                for following in lines[index + 1:index + 5]:
                    if actual == title or following.page != line.page or not title.startswith(actual):
                        break
                    continuation = following.text.strip()
                    if continuation and not re.fullmatch(r"\((?:normative|informative)\)", continuation):
                        actual = _clean_title(f"{actual} {continuation}")
                if actual.rstrip(".") == title:
                    detected.append(_layout_heading(document, line, NodeKind.CLAUSE, label, title, annex=bool(annex)))
                    found.add(key)
                    continue
        # The contents list only the upper heading levels. Deeper clauses
        # have a short label gap and a single title column.
        if subclause := ISO_SUBCLAUSE_RE.fullmatch(line.text):
            label, title = subclause.groups()
            root = label.split(".", 1)[0]
            if root in contents_labels and label not in contents_labels and "   " not in title:
                detected.append(_layout_heading(document, line, NodeKind.CLAUSE, label, _clean_title(title)))
                continue
        if terms_start <= line.page.number <= terms_end and (term := ISO_TERM_NUMBER_RE.fullmatch(line.text)):
            for following_index in range(index + 1, len(lines)):
                following = lines[following_index]
                if following.page != line.page or ISO_TERM_NUMBER_RE.fullmatch(following.text):
                    break
                if following.text.strip():
                    if not ISO_CLAUSE_RE.fullmatch(following.text):
                        detected.append(_layout_heading(
                            document, line, NodeKind.CLAUSE, term[1], _clean_title(following.text),
                        ))
                    break
        elif caption := ISO_CAPTION_RE.fullmatch(line.text):
            kind = NodeKind.TABLE if caption[1] == "Table" else NodeKind.FIGURE
            title = caption[3]
            caption_end = None
            if kind == NodeKind.FIGURE:
                # ISO puts the figure caption below the diagram. A wrapped
                # caption continues on an immediately adjacent centered line.
                caption_end = line.start_offset + len(line.text.rstrip())
                if index + 1 < len(lines):
                    following = lines[index + 1]
                    if (
                        following.page == line.page
                        and following.text.strip()
                        and len(following.text) - len(following.text.lstrip()) > caption.start(1)
                        and not ISO_CAPTION_RE.fullmatch(following.text)
                    ):
                        title = f"{title} {following.text.strip()}"
                        caption_end = following.start_offset + len(following.text.rstrip())
            detected.append(_layout_heading(
                document, line, kind, caption[2], _clean_title(title), caption_end=caption_end,
            ))
        elif formula := ISO_FORMULA_RE.search(line.text):
            # The right-aligned number locates the formula; layout text can
            # place other parts of the expression on either side of this row.
            detected.append(_layout_heading(document, line, NodeKind.EQUATION, formula[1], f"Formula {formula[1]}"))
        elif line.text.strip() == "Bibliography":
            in_bibliography = True
        elif in_bibliography and (reference := ETSI_BIBLIOGRAPHY_RE.fullmatch(line.text)):
            detected.append(_layout_heading(
                document, line, NodeKind.BIBLIOGRAPHY, reference["label"], _clean_title(reference["title"]),
            ))
    diagnostics = tuple(
        StructureDiagnostic(
            code="contents-heading-not-found", severity=DiagnosticSeverity.WARNING,
            message=f"contents section {label} has no matching heading on PDF page {number}: {title}",
            document_id=document.document_id,
        )
        for (label, number), title in contents.items()
        if number in body_numbers and (label, number) not in found
    )
    return tuple(detected), diagnostics


def _itu_candidate_from_line(
    document: StandardDocument, lines: tuple[_Line, ...], index: int,
) -> DetectedHeading | None:
    line = lines[index]
    if line.text.strip() == "recommends":
        return _layout_heading(document, line, NodeKind.CLAUSE, "recommendations", "Recommendations")
    if match := ITU_CLAUSE_RE.fullmatch(line.text):
        label, title = match.groups()
        title_lines = [title]
        for following in lines[index + 1:index + 5]:
            if (
                following.page != line.page or not following.text.strip()
                or not following.text.startswith(" " * match.start(2))
                or ITU_CAPTION_RE.match(following.text)
            ):
                break
            title_lines.append(following.text)
        title = re.sub(r"\s+\[\d+\]$", "", _clean_title(" ".join(title_lines)))
        return _layout_heading(
            document, line, NodeKind.CLAUSE, label, title,
            index_evidence=line.index_evidence,
        )
    if match := ITU_ANNEX_RE.fullmatch(line.text):
        label = match.group(1)
        title_lines = []
        for following in lines[index + 1:index + 8]:
            if following.page != line.page or (title_lines and not following.text.strip()):
                break
            if following.text.strip():
                title_lines.append(following.text)
        return _layout_heading(
            document, line, NodeKind.CLAUSE, f"A{label}",
            _clean_title(" ".join(title_lines)) or f"Annex {label}",
            annex=True, index_evidence=line.index_evidence,
        )
    if match := ITU_CAPTION_RE.fullmatch(line.text):
        name, label, continuation = match.groups()
        title = f"{name.title()} {label}"
        caption_end = line.start_offset + len(line.text.rstrip())
        if not continuation and index + 1 < len(lines):
            following = lines[index + 1]
            following_title = _clean_title(following.text)
            if (
                following.page == line.page
                and following_title
                and following_title != "Number of"  # Beginning of the Annex 7 field-table header.
                and not (ITU_CLAUSE_RE.match(following.text) or ITU_CAPTION_RE.match(following.text))
                and not re.search(r"\S[ \t]{3,}\S", following.text)
            ):
                title = re.sub(r"\s+\[\d+\]$", "", following_title)
                caption_end = following.start_offset + len(following.text.rstrip())
        return _layout_heading(
            document, line, NodeKind(name.lower()), label, title,
            continued=continuation is not None, index_evidence=line.index_evidence,
            caption_end=caption_end if name == "FIGURE" else None,
        )
    return None


def _flexray_headings(
    document: StandardDocument, lines: tuple[_Line, ...], contents_pages: Iterable[tuple[int, str]],
) -> tuple[tuple[DetectedHeading, ...], tuple[StructureDiagnostic, ...]]:
    contents_pages = tuple(contents_pages)
    contents = _flexray_contents(contents_pages)
    contents_numbers = {number for number, _ in contents_pages}
    body_numbers = {line.page.number for line in lines} - contents_numbers
    detected = []
    found = set()
    # Bibliography entries are defined in the opening references clauses. The same
    # token at the start of a line elsewhere may be an ordinary wrapped citation.
    reference_titles = {"references", "flexray consortium documents", "non-consortium documents"}
    in_references = False
    is_epl = document.document_id.startswith("flexray-epl-")
    for index, line in enumerate(lines):
        if line.page.number not in body_numbers:
            continue
        if match := FLEXRAY_HEADING_RE.fullmatch(line.text):
            label = _flexray_label(match)
            key = label, line.page.number
            if title := contents.get(key):
                words = _clean_title(match.group("title") or "").casefold()
                # The protocol specification puts chapter titles and some long
                # section titles on a second line. Require the complete title.
                folded = title.casefold()
                for following in lines[index + 1:index + 3]:
                    if words == folded or following.page != line.page or not folded.startswith(words):
                        break
                    words = _clean_title(f"{words} {following.text}").casefold()
                if words == folded:
                    detected.append(_layout_heading(document, line, NodeKind.CLAUSE, label, title))
                    found.add(key)
                    in_references = folded in reference_titles
                    continue
        caption = FLEXRAY_CAPTION_RE.fullmatch(line.text)
        if caption is None and is_epl:
            caption = FLEXRAY_EPL_GLOSSARY_RE.fullmatch(line.text)
        if caption is not None:
            kind = NodeKind.TABLE if caption.group("kind") == "Table" else NodeKind.FIGURE
            detected.append(_layout_heading(
                document, line, kind, caption.group("label"), _clean_title(caption.group("title")),
            ))
        elif in_references and (match := FLEXRAY_BIBLIOGRAPHY_RE.fullmatch(line.text)):
            detected.append(_layout_heading(
                document, line, NodeKind.BIBLIOGRAPHY, match.group("label"), _clean_title(match.group("title")),
            ))
    diagnostics = tuple(
        StructureDiagnostic(
            code="contents-heading-not-found", severity=DiagnosticSeverity.WARNING,
            message=f"contents section {label} has no matching heading on PDF page {number}: {title}",
            document_id=document.document_id,
        )
        for (label, number), title in contents.items()
        if number in body_numbers and (label, number) not in found
    )
    return tuple(detected), diagnostics


def detect_heading_candidates(
    document: StandardDocument, pages: Iterable[tuple[int, str]]
) -> tuple[DetectedHeading, ...]:
    """Return permissively detected headings with source and page evidence."""

    _, page_records, lines = _prepare_pages(document, pages)
    if document.document_id.startswith("flexray-"):
        contents = ((page.number, page.text) for page in page_records if page.region == PageRegion.INDEX)
        return _flexray_headings(document, lines, contents)[0]
    if document.document_id == "iso-11898-1-2024":
        contents = ((page.number, page.text) for page in page_records if page.region == PageRegion.INDEX)
        return _iso_headings(document, lines, contents)[0]
    return tuple(
        detected
        for index in range(len(lines))
        if (detected := _candidate_from_line(document, lines, index)) is not None
    )


def _local_rejection(detected: DetectedHeading) -> str | None:
    candidate = detected.candidate
    if detected.body_heading:
        return None
    if candidate.kind == NodeKind.CLAUSE and re.match(r"ieee8021[a-z]", candidate.span.document_id):
        if candidate.label.startswith("0.") or candidate.label == "X.509":
            return "numeric expression or external document designation"
        if (candidate.span.document_id == "ieee8021q-2022" and candidate.span.pdf_page_start == 887
                and candidate.label in {"6", "7"}):
            return "numbered steps in the MIB description"
    if candidate.kind == NodeKind.FIGURE and candidate.span.document_id == "ieee8021q-2022":
        if candidate.raw_heading.startswith("Figure 23-4—both attached Bridges"):
            return "a sentence continues an inline reference"
        if candidate.label == "25-1" and candidate.span.pdf_page_start == 1340:
            return "diagram label superseded by the printed Figure 25-13 caption"
    if candidate.kind == NodeKind.CLAUSE and MEASUREMENT_TITLE_RE.match(candidate.title):
        return "numeric label is followed by a measurement unit"
    if candidate.kind == NodeKind.CLAUSE and CALCULATION_TITLE_RE.match(candidate.title):
        return "numeric label is part of a calculation"
    if candidate.raw_heading.startswith("Annex ") and not detected.annex_marker:
        return "annex reference has no normative or informative marker"
    if detected.separator_width > 4:
        return "wide column gap is characteristic of a table row, not a heading"
    if (
        candidate.kind == NodeKind.CLAUSE
        and candidate.title[:1].islower()
        and not detected.separate_paragraph
    ):
        return "lowercase text after the numeric label continues a reference or sentence"
    if candidate.kind == NodeKind.CLAUSE and REFERENCE_CONTINUATION_RE.match(
        candidate.title
    ):
        return "text after the numeric label continues a reference or sentence"
    if (
        candidate.kind == NodeKind.CLAUSE
        and "." not in candidate.label
        and detected.line_number > 12
        and not detected.separate_paragraph
        and not detected.annex_marker
    ):
        return "top-level clause or annex is not positioned as a page heading"
    return None


def _section_span(
    document: StandardDocument,
    text: str,
    pages: tuple[_Page, ...],
    start: int,
    requested_end: int,
) -> SourceSpan:
    start_page_index = next(
        (
            index
            for index, page in enumerate(pages)
            if page.start_offset <= start < page.end_offset
        ),
        None,
    )
    if start_page_index is None:
        raise AssertionError("a canonical heading must overlap an extracted page")
    end = requested_end
    end_page = pages[start_page_index]
    for index in range(start_page_index + 1, len(pages)):
        previous = pages[index - 1]
        page = pages[index]
        if page.start_offset >= requested_end:
            break
        if page.number != previous.number + 1:
            end = min(end, previous.end_offset)
            break
        end_page = page
    end = max(start + 1, end)
    if end <= end_page.start_offset:
        end_page = pages[start_page_index]
    return SourceSpan(
        document_id=document.document_id,
        pdf_page_start=pages[start_page_index].number,
        pdf_page_end=end_page.number,
        start_offset=start,
        end_offset=end,
        text_sha256=_sha256(text[start:end]),
    )


def _parent_label(label: str) -> str | None:
    if "." not in label:
        return label.split("-", 1)[0] if re.fullmatch(ITU_CLAUSE_LABEL, label) else None
    return label.rsplit(".", 1)[0]


def _iso_table_prose_pattern(contents_pages: Iterable[tuple[int, str]]) -> re.Pattern:
    # The first contents entry and the main text share a left margin.
    margin = next(
        (len(match[1]) for _, text in contents_pages
         if (match := re.search(r"^( *)1[ \t]+\S[^\n]*\.{4,}\s*1[ \t]*$", text, re.MULTILINE))),
        0,
    )
    return re.compile(rf"(?:\n[ \t]*\n|\f) {{{margin}}}(?P<first_line>[A-Z—][^\n\f]*)")


def _table_prose_start(
    pattern: re.Pattern, text: str, heading_end: int, section_end: int, *,
    standalone_notes_are_prose: bool = False,
) -> int | None:
    # Keep aligned rows and explicit table notes with the table.
    for match in pattern.finditer(text, heading_end, section_end):
        first_line = match["first_line"]
        if standalone_notes_are_prose and re.match(r"NOTE[ \t]+\S", first_line):
            # The ISO table note is contiguous with the rows. A blank gap
            # and the clause margin place a standalone note outside the table.
            return match.start("first_line")
        if not re.search(r"\S[ \t]{3,}\S", first_line) and not re.match(r"(?:NOTE|Notes? (?:to|for))\b", first_line):
            return match.start("first_line")
    return None


def select_janus_pages(document: StandardDocument, full_pages: list[tuple[int, str]]) -> StructureAnalysis:
    """Keep clause ownership across page breaks without indexing unselected text."""
    full = analyze_structure(replace(document, extracted_pdf_pages=None), full_pages)
    selected = set(document.page_numbers)
    pages = [page for page in full_pages if page[0] in selected]
    text, records, lines = _prepare_pages(document, pages)
    # Each contiguous run has a single offset translation. Never join text
    # across an omitted page, even within the same annex.
    runs = []
    starts = {record.number: record.start_offset for record in records}
    offset = 0
    for number, body in full_pages:
        if number in selected:
            if number - 1 not in selected:
                runs.append((offset, offset + len(body), offset - starts[number]))
            else:
                start, _, shift = runs[-1]
                runs[-1] = (start, offset + len(body), shift)
        offset += len(body) + 1

    def clipped(span: SourceSpan):
        for start, end, shift in runs:
            left = max(span.start_offset, start)
            right = min(span.end_offset, end)
            if left < right and full.text[left:right].strip():
                yield _section_span(document, text, records, left - shift, right - shift)

    nodes = []
    for node in full.nodes:
        spans = tuple(part for span in node.source_spans for part in clipped(span))
        if spans:
            nodes.append(replace(node, source_spans=spans))
    ids = {node.node_id for node in nodes}
    nodes = tuple(replace(
        node, parent_id=node.parent_id if node.parent_id in ids else None,
        child_ids=tuple(child for child in node.child_ids if child in ids),
    ) for node in nodes)
    detected = tuple(
        heading for index in range(len(lines))
        if (heading := _janus_heading(document, lines, index)) is not None
    )
    occurrences = tuple(
        replace(original, candidate=heading.candidate)
        for original, heading in zip(
            (item for item in full.occurrences if item.candidate.span.pdf_page_start in selected),
            detected, strict=True,
        )
    )
    diagnostics = tuple(
        replace(item, span=part) for item in full.diagnostics if item.span
        for part in clipped(item.span)
    )
    return StructureAnalysis(document, text, detected, occurrences, nodes, diagnostics)


def _asn_headings(document, lines):
    """Keep adjacent documentation with its assignment in the pinned ETSI modules."""
    headings = []
    comment = None
    previous = ""
    for line in lines:
        text = line.text.strip()
        if not text:
            continue
        if text.startswith(document.title) and text[len(document.title):].lstrip().startswith("{"):
            headings.append(_layout_heading(document, line, NodeKind.CLAUSE, document.title, document.title))
        if text.startswith("/**"):
            comment = line
        if "::=" in text and not text.startswith("DEFINITIONS "):
            name = text.split("::=", 1)[0].split()[0]
            start = comment if comment and previous.endswith("*/") else line
            headings.append(_layout_heading(document, start, NodeKind.DEFINITION, name, name))
            comment = None
        previous = text
    return tuple(headings)


def _outline_headings(document, lines, outline):
    """Anchor reviewed publisher bookmarks to actual lines in the layout text."""
    by_page = defaultdict(list)
    for line in lines:
        by_page[line.page.number].append(line)
    found = []
    annex = None
    pattern = re.compile(
        r"(Annex \d+|A\d+-\d+(?:\.\d+)*|\d+(?:\.\d+)*|Appendix [A-Z]|"
        r"[A-Z]\.\d+(?:\.\d+)*|APPENDIX 18|Scope|Acknowledgments|Authors' Addresses)(?:\.|[A-Z]|\s|$)"
    )
    autosar = document.document_id.startswith("autosar-")
    if autosar:
        pattern = re.compile(r"(\d+(?:\.\d+)*|[A-Z](?:\.\d+)*)\s")
    nr = document.document_id.startswith("etsi-ts-138")
    if nr:
        # Release 16 inserts clauses such as 10.2A and 5.22.1.3.1a.
        pattern = re.compile(r"(\d+(?:\.\d+)*[a-zA-Z]?)\s")
    for page, heading in outline:
        match = pattern.match(heading)
        if not match or page not in by_page:
            continue
        printed = match[1]
        label = printed
        if printed.startswith("Annex "):
            annex = label = "A" + printed.split()[1]
        elif printed.startswith(("Appendix ", "APPENDIX ")):
            label = printed.split()[1]
        elif annex and printed[0].isdigit():
            label = f"{annex}-{printed}"
        elif printed in ("Scope", "Acknowledgments", "Authors' Addresses"):
            label = printed.lower().replace("'", "").replace(" ", "-")

        # M.2092-2 sometimes joins a title to its number, and sometimes
        # prints a dotted contents entry on the same page as the heading.
        anchor = re.compile(r"^\s*" + re.escape(printed) + r"(?:\.(?!\d)|[A-Z]|\s|$)")
        if nr:
            anchor = re.compile(r"^" + re.escape(printed) + r"\s")
        if autosar:
            # Flush-left headings distinguish Annex A from the AUTOSAR running header.
            anchor = re.compile(r"^" + re.escape(printed) + r"\s+\S")
        matches = [line for line in by_page[page] if "..." not in line.text and anchor.match(line.text)]
        # Numbered lists and footnotes can repeat the section number.
        # Only the full bookmark title may disambiguate those anchors.
        if len(matches) > 1:
            matches = [line for line in matches if " ".join(line.text.split()) == heading]
        if len(matches) != 1:
            raise ValueError(f"{document.document_id} page {page}: {len(matches)} anchors for {printed}")
        title = heading[len(printed):].lstrip(". –") or printed
        found.append(_layout_heading(
            document, matches[0], NodeKind.CLAUSE, label, title,
            annex=printed.startswith(("Annex ", "Appendix ", "APPENDIX ")) or (autosar and printed.isalpha()),
        ))
    if document.document_id.startswith("itu-r-"):
        recommends, = (line for line in lines if line.text.strip() == "recommends")
        found.append(_layout_heading(document, recommends, NodeKind.CLAUSE, "recommends", "recommends"))
    if not found or len({item.candidate.label for item in found}) != len(found):
        raise ValueError(f"{document.document_id}: missing or duplicate outline labels")
    return tuple(sorted(found, key=lambda item: item.candidate.span.start_offset))


def _automotive_headings(document, lines, detected):
    """Reviewed body locations in the combined IEEE 1588 and 802.1AS collection."""
    key = document.document_id
    if key in {"ieee80211-2020", "ieee80211-2024", "ieee80211be-2024"}:
        locations = {
            "ieee80211-2020": {(2996, "20.6.2.3.3.3")},
            "ieee80211-2024": {
                (777, "9.3.3"), (3529, "20.5.3.2.4.2"), (3531, "20.5.3.2.4.5"),
                (3537, "20.6.2.3.3.3"), (3915, "25.3.11"), (4217, "27.3.11.7.3"),
                (4525, "28.5.9.5.6"), (4527, "28.5.9.5.7"),
            },
            "ieee80211be-2024": {(172, "9.3.3")},
        }[key]
        detected = tuple(
            replace(item, body_heading=True)
            if (item.candidate.span.pdf_page_start, item.candidate.label) in locations else item
            for item in detected
            # The first occurrence is a diagram annotation, not the Data field heading.
            if not (key == "ieee80211be-2024" and item.candidate.label == "36.3.13"
                    and item.candidate.span.pdf_page_start == 684)
        )
    captions = {
        "ieee80211be-2024": (246, 286, r"Figure (9-1074[ab][a-z])—(.+)"),
        "ieee8021as-2020": (172, 172, r"Table (11-2) — (.+)"),
        "ieee8021q-2018": (193, 193, r"Table (8-3)—(TPMR component Reserved addresses)"),
        "ieee80211bd-2022": (87, 124, r"Table (32-6|32-8|32-20)—(.+)"),
        "ieee8021ae-2018": (33, 33, r"Figure (6-2)—(.+)"),
        "ieee1588-2019": (24, 24, r"(3\.1\.81) (traceability): .+"),
    }
    if key not in captions:
        return detected
    first, last, pattern = captions[key]
    extra = []
    for i, line in enumerate(lines):
        if first <= line.page.number <= last and (match := re.fullmatch(pattern, line.text.strip())):
            # The MACsec page also contains an embedded duplicate above the drawing.
            if key == "ieee8021ae-2018" and line.number != 24:
                continue
            kind = (NodeKind.FIGURE if pattern.startswith("Figure") else
                    NodeKind.TABLE if pattern.startswith("Table") else NodeKind.CLAUSE)
            title = match[2]
            caption_end = None
            if key == "ieee80211be-2024":
                # The caption is below the figure. After its last centered
                # line, the surrounding clause resumes in the body column.
                end = line
                if i + 1 < len(lines):
                    following = lines[i + 1]
                    if following.page == line.page and re.match(r" {12,}\S", following.text):
                        title += " " + following.text.strip()
                        end = following
                caption_end = end.start_offset + len(end.text.rstrip())
            extra.append(_layout_heading(document, line, kind, match[1], title, caption_end=caption_end))
    return tuple(sorted((*detected, *extra), key=lambda h: h.candidate.span.start_offset))


def analyze_structure(
    document: StandardDocument,
    pages: Iterable[tuple[int, str]],
    *,
    contents_pages: Iterable[tuple[int, str]] | None = None,
    outline: Iterable[tuple[int, str]] | None = None,
    labelled_lines: dict[tuple[int, int], tuple[str, str]] | None = None,
    automotive_ieee: bool = False,
    tiny_node_characters: int = 20,
    oversized_node_characters: int = 200_000,
) -> StructureAnalysis:
    """Detect, classify, link, and diagnose structural occurrences in one document."""

    if tiny_node_characters < 0:
        raise ValueError("tiny_node_characters must be non-negative")
    if oversized_node_characters <= tiny_node_characters:
        raise ValueError("oversized_node_characters must exceed tiny_node_characters")

    supplied = tuple(pages)
    text, page_records, lines = _prepare_pages(document, supplied)
    diagnostics: list[StructureDiagnostic] = []
    is_flexray = document.document_id.startswith("flexray-")
    is_itu = document.document_id.startswith("itu-r-")
    is_iso = document.document_id == "iso-11898-1-2024"
    is_janus = document.document_id == "anep-87-a-v2"
    split_object_prose = is_itu or is_iso or is_janus or outline is not None or labelled_lines is not None
    page_runs: dict[int, int] = {}
    if split_object_prose:
        for page in page_records:
            page_runs[page.number] = page_runs.get(page.number - 1, page.number)
    if labelled_lines is not None:
        detected = tuple(
            _layout_heading(document, line, NodeKind.CLAUSE, *labelled_lines[line.page.number, line.number])
            for line in lines if (line.page.number, line.number) in labelled_lines
        )
    elif document.document_id.startswith("asn1-"):
        detected = _asn_headings(document, lines)
    elif outline is not None:
        detected = _outline_headings(document, lines, outline)
    elif is_flexray or is_iso:
        if contents_pages is None:
            contents_pages = ((page.number, page.text) for page in page_records if page.region == PageRegion.INDEX)
        headings = _iso_headings if is_iso else _flexray_headings
        contents_pages = tuple(contents_pages)
        detected, heading_diagnostics = headings(document, lines, contents_pages)
        diagnostics.extend(heading_diagnostics)
    else:
        detected = tuple(
            item
            for index in range(len(lines))
            if (item := _candidate_from_line(document, lines, index)) is not None
        )
    if document.document_id.startswith("etsi-ts-103836-4-1-v") and labelled_lines is not None:
        tables = [
            _layout_heading(document, line, NodeKind.TABLE, match[1], match[2])
            for line in lines if (match := re.fullmatch(r" +Table (4|7|13): +(.+)", line.text))
        ]
        detected = tuple(sorted((*detected, *tables), key=lambda h: h.candidate.span.start_offset))
    if automotive_ieee and document.extracted_pdf_pages is None:
        detected = _automotive_headings(document, lines, detected)
    grouped: dict[tuple[NodeKind, str], list[int]] = defaultdict(list)
    for index, item in enumerate(detected):
        grouped[(item.candidate.kind, item.candidate.label)].append(index)

    classifications: list[OccurrenceClassification | None] = [None] * len(detected)
    reasons: list[str | None] = [None] * len(detected)
    canonical_indexes: set[int] = set()

    for (kind, label), indexes in grouped.items():
        if len(indexes) > 1:
            diagnostics.append(
                StructureDiagnostic(
                    code="duplicate-label-candidates",
                    severity=DiagnosticSeverity.INFO,
                    message=f"{kind.value} {label} has {len(indexes)} source occurrences",
                    document_id=document.document_id,
                )
            )
        viable: list[int] = []
        for index in indexes:
            item = detected[index]
            if item.index_evidence:
                classifications[index] = OccurrenceClassification.INDEX_ENTRY
                continue
            reviewed_clause = kind == NodeKind.CLAUSE and (is_flexray or split_object_prose)
            rejection = None if reviewed_clause else _local_rejection(item)
            if rejection is not None:
                classifications[index] = OccurrenceClassification.REJECTED
                reasons[index] = rejection
                diagnostics.append(
                    StructureDiagnostic(
                        code="false-heading-candidate",
                        severity=DiagnosticSeverity.WARNING,
                        message=f"rejected {kind.value} {label}: {rejection}",
                        document_id=document.document_id,
                        span=item.candidate.span,
                    )
                )
            else:
                viable.append(index)

        non_continued = [index for index in viable if not detected[index].explicit_continuation]
        continued = [index for index in viable if detected[index].explicit_continuation]
        if document.document_id in {"ieee8021q-2022", "ieee8021dc-2024"} and kind == NodeKind.FIGURE:
            # A label embedded in the diagram precedes the printed caption
            # on the same page. Only the latter reliably names the figure.
            by_page = defaultdict(list)
            for index in non_continued:
                by_page[detected[index].candidate.span.pdf_page_start].append(index)
            for same_page in by_page.values():
                if len(same_page) == 2:
                    first = same_page[0]
                    non_continued.remove(first)
                    continued.append(first)
        if document.document_id == "ieee8021q-2022" and label in {"A.8", "A.9", "A.10"} and kind == NodeKind.CLAUSE:
            # The PICS tables repeat their heading above the remaining rows.
            if len(non_continued) == 2 and len({detected[i].candidate.title for i in non_continued}) == 1:
                continued.append(non_continued.pop())
        if document.document_id == "ieee8021cb-2017-cor1-2026" and kind == NodeKind.CLAUSE and label == "12.6":
            # The replacement title is part of the correction instruction.
            if len(non_continued) == 2:
                continued.append(non_continued.pop())
        if len(non_continued) == 1:
            canonical = non_continued[0]
            classifications[canonical] = OccurrenceClassification.CANONICAL
            canonical_indexes.add(canonical)
            for index in continued:
                classifications[index] = OccurrenceClassification.CONTINUATION
        elif (
            kind in {NodeKind.TABLE, NodeKind.FIGURE}
            and len(non_continued) > 1
            and all(
                detected[right].candidate.span.pdf_page_start
                == detected[left].candidate.span.pdf_page_start + 1
                for left, right in zip(non_continued, non_continued[1:])
            )
        ):
            canonical = non_continued[0]
            classifications[canonical] = OccurrenceClassification.CANONICAL
            canonical_indexes.add(canonical)
            for index in non_continued[1:] + continued:
                classifications[index] = OccurrenceClassification.CONTINUATION
        elif not non_continued and len(continued) == 1:
            index = continued[0]
            reason = "continuation caption has no canonical body caption in the selected pages"
            classifications[index] = OccurrenceClassification.AMBIGUOUS
            reasons[index] = reason
        elif viable:
            reason = "multiple plausible body headings share the same document, kind, and label"
            for index in viable:
                classifications[index] = OccurrenceClassification.AMBIGUOUS
                reasons[index] = reason

        for index in viable:
            if classifications[index] == OccurrenceClassification.AMBIGUOUS:
                diagnostics.append(
                    StructureDiagnostic(
                        code="unresolved-heading-ambiguity",
                        severity=DiagnosticSeverity.ERROR,
                        message=f"ambiguous {kind.value} {label}: {reasons[index]}",
                        document_id=document.document_id,
                        span=detected[index].candidate.span,
                    )
                )

    # Classification is total by construction; keep an assertion close to that contract.
    if any(classification is None for classification in classifications):
        raise AssertionError("every detected heading must be classified")

    canonical_order = sorted(
        canonical_indexes, key=lambda index: detected[index].candidate.span.start_offset
    )
    node_ids = {
        index: canonical_node_id(
            document.document_id,
            detected[index].candidate.kind,
            detected[index].candidate.label,
        )
        for index in canonical_order
    }
    node_id_by_key = {
        (detected[index].candidate.kind, detected[index].candidate.label): node_ids[index]
        for index in canonical_order
    }

    occurrences: list[SourceOccurrence] = []
    for index, item in enumerate(detected):
        classification = classifications[index]
        key = (item.candidate.kind, item.candidate.label)
        node_id = None
        reason = reasons[index]
        if classification == OccurrenceClassification.CANONICAL:
            node_id = node_ids[index]
        elif classification == OccurrenceClassification.CONTINUATION:
            node_id = node_id_by_key[key]
        elif classification == OccurrenceClassification.INDEX_ENTRY:
            node_id = node_id_by_key.get(key)
            if node_id is None:
                reason = "index entry has no canonical body object in the selected pages"
        occurrences.append(
            SourceOccurrence(
                candidate=item.candidate,
                classification=classification,
                node_id=node_id,
                reason=reason,
            )
        )

    body_boundary_indexes = sorted(
        (
            index
            for index, classification in enumerate(classifications)
            if detected[index].candidate.kind != NodeKind.EQUATION and classification
            in {
                OccurrenceClassification.CANONICAL,
                OccurrenceClassification.CONTINUATION,
                OccurrenceClassification.AMBIGUOUS,
            }
        ),
        key=lambda index: detected[index].candidate.span.start_offset,
    )
    node_spans: dict[str, list[SourceSpan]] = defaultdict(list)
    prose_owner = None
    prose_run = None
    iso_table_prose = _iso_table_prose_pattern(contents_pages) if is_iso else None
    iso_bibliography = next(
        (page for page in page_records if page.text.lstrip().startswith("Bibliography\n")), None,
    ) if is_iso else None
    # Preserve blank leaves and the back cover in the page archive, but
    # exclude them from clause spans before clipping a partial selection.
    janus_breaks = [
        page.start_offset for page in page_records
        if page.text.strip() in {"INTENTIONALLY BLANK", "ANEP-87 (A)(2)"}
    ] if is_janus else []
    for boundary_index, index in enumerate(body_boundary_indexes):
        classification = classifications[index]
        if classification not in {
            OccurrenceClassification.CANONICAL,
            OccurrenceClassification.CONTINUATION,
        }:
            continue
        candidate = detected[index].candidate
        requested_end = (
            detected[body_boundary_indexes[boundary_index + 1]].candidate.span.start_offset
            if boundary_index + 1 < len(body_boundary_indexes)
            else len(text)
        )
        if document.document_id == "iso-iec-7498-1-1994" and candidate.label == "5.8.1.9":
            # The next OCR paragraph is a boundary, not a reviewed heading.
            requested_end = text.index("\n5.8.1.10 reassembling:", candidate.span.start_offset)
        if document.document_id == "ieee8021q-2018" and candidate.label in {"3.184", "3.268"}:
            following = {"3.184": "3.185 Protection Segment:", "3.268": "3.269 Traffic Engineering Database"}
            requested_end = text.index(following[candidate.label], candidate.span.start_offset)
        if document.document_id == "itu-radio-regulations-2024-volume-2" and requested_end < len(text):
            # Each appendix starts on a new page beneath its own APxx folio.
            requested_end = text.rindex("\f", candidate.span.start_offset, requested_end)
        for offset in janus_breaks:
            if candidate.span.start_offset < offset < requested_end:
                requested_end = offset
                break
        if iso_bibliography is not None:
            if candidate.span.pdf_page_start < iso_bibliography.number:
                requested_end = min(requested_end, iso_bibliography.start_offset)
            elif candidate.kind == NodeKind.BIBLIOGRAPHY:
                requested_end = min(requested_end, iso_bibliography.end_offset)
        if split_object_prose:
            start = candidate.span.start_offset
            # A centered heading on the next page can leave only indentation
            # from that page in this node. Keep the span on its content pages.
            requested_end = start + len(text[start:requested_end].rstrip())
        requested_end = max(requested_end, candidate.span.end_offset)
        node_id = node_id_by_key[(candidate.kind, candidate.label)]
        if split_object_prose:
            run = page_runs[candidate.span.pdf_page_start]
            if run != prose_run:
                prose_owner = None
                prose_run = run
            if candidate.kind == NodeKind.CLAUSE:
                prose_owner = node_id
        elif automotive_ieee and candidate.kind == NodeKind.CLAUSE:
            prose_owner = node_id
        span = _section_span(
            document, text, page_records, candidate.span.start_offset, requested_end,
        )
        caption_end = detected[index].caption_end
        prose_start = None
        if caption_end is not None:
            tail = text[caption_end:span.end_offset]
            description = tail.lstrip()
            if is_itu and ITU_FIGURE_STEP_RE.match(description):
                # Annex 5 labels each sequence diagram above the image and
                # prints its numbered step description below it.
                paragraph_end = re.search(r"\n[ \t]*\n|\f", description)
                description_start = span.end_offset - len(description)
                caption_end = description_start + (
                    paragraph_end.start() if paragraph_end else len(description)
                )
                tail = text[caption_end:span.end_offset]
            if tail.strip():
                prose_start = caption_end + len(tail) - len(tail.lstrip())
            requested_end = min(requested_end, caption_end)
        elif split_object_prose and candidate.kind == NodeKind.TABLE:
            pattern = iso_table_prose if is_iso else ITU_PROSE_PARAGRAPH_RE
            prose_start = _table_prose_start(
                pattern, text, candidate.span.end_offset, span.end_offset,
                standalone_notes_are_prose=is_iso,
            )
            if prose_start is not None:
                start = candidate.span.start_offset
                requested_end = start + len(text[start:prose_start].rstrip())
        if prose_start is not None and prose_owner is not None:
            node_spans[prose_owner].append(
                _section_span(document, text, page_records, prose_start, span.end_offset)
            )
        if requested_end < span.end_offset:
            span = _section_span(document, text, page_records, candidate.span.start_offset, requested_end)
        node_spans[node_id].append(span)

    if is_janus:
        # Table I's notes are printed below the CRC section on PDF page 17.
        # Preserve physical offsets but assign the notes to the packet fields.
        packet = node_id_by_key.get((NodeKind.CLAUSE, "2.1.1"))
        crc = node_id_by_key.get((NodeKind.CLAUSE, "2.1.2"))
        if packet and crc:
            span = node_spans[crc][-1]
            notes = text.find("\n1 In case of a JANUS baseline packet", span.start_offset, span.end_offset)
            if notes >= 0:
                node_spans[crc][-1] = _section_span(document, text, page_records, span.start_offset, notes)
                node_spans[packet].append(_section_span(document, text, page_records, notes + 1, span.end_offset))

    provisional: dict[int, dict] = {}
    canonical_clause_by_label = {
        detected[index].candidate.label: (index, node_ids[index])
        for index in canonical_order
        if detected[index].candidate.kind == NodeKind.CLAUSE
    }
    container_ids = set()
    preceding_clause_id: str | None = None
    preceding_run = None
    for index in canonical_order:
        candidate = detected[index].candidate
        start = candidate.span.start_offset
        section_spans = (
            (candidate.span,) if candidate.kind == NodeKind.EQUATION
            else tuple(node_spans[node_ids[index]])
        )

        parent_id: str | None = None
        if split_object_prose:
            run = page_runs[candidate.span.pdf_page_start]
            if run != preceding_run:
                preceding_clause_id = None
                preceding_run = run
        if candidate.kind == NodeKind.CLAUSE:
            expected_parent = _parent_label(candidate.label)
            if expected_parent is not None:
                parent = canonical_clause_by_label.get(expected_parent)
                if (
                    parent is not None
                    and detected[parent[0]].candidate.span.start_offset < start
                ):
                    parent_id = parent[1]
                    container_ids.add(parent_id)
                else:
                    diagnostics.append(
                        StructureDiagnostic(
                            code="missing-parent",
                            severity=DiagnosticSeverity.WARNING,
                            message=(
                                f"clause {candidate.label} has no canonical parent "
                                f"clause {expected_parent} in this document selection"
                            ),
                            document_id=document.document_id,
                            node_id=node_ids[index],
                            span=candidate.span,
                        )
                    )
            preceding_clause_id = node_ids[index]
        elif not (is_iso and candidate.kind == NodeKind.BIBLIOGRAPHY):
            parent_id = preceding_clause_id

        provisional[index] = {
            "candidate": candidate,
            "spans": section_spans,
            "parent_id": parent_id,
        }

    children: dict[str, list[str]] = defaultdict(list)
    for index in canonical_order:
        parent_id = provisional[index]["parent_id"]
        if parent_id is not None:
            children[parent_id].append(node_ids[index])

    # Container headings can end immediately before their first subclause.
    # A figure locator may contain just its printed label.
    for index in canonical_order:
        candidate = provisional[index]["candidate"]
        spans = provisional[index]["spans"]
        size = sum(span.end_offset - span.start_offset for span in spans)
        caption = candidate.kind == NodeKind.FIGURE and (is_iso or detected[index].caption_end is not None)
        if size < tiny_node_characters:
            if candidate.kind == NodeKind.EQUATION or caption or node_ids[index] in container_ids:
                continue
            code, description = "tiny-node", f"only {size}"
        elif size > oversized_node_characters:
            code, description = "oversized-node", str(size)
        else:
            continue
        diagnostics.append(
            StructureDiagnostic(
                code=code,
                severity=DiagnosticSeverity.WARNING,
                message=f"{node_ids[index]} contains {description} extracted characters",
                document_id=document.document_id,
                node_id=node_ids[index],
                span=spans[0],
            )
        )

    nodes = tuple(
        StandardNode(
            document_id=document.document_id,
            kind=provisional[index]["candidate"].kind,
            label=provisional[index]["candidate"].label,
            title=provisional[index]["candidate"].title,
            source_spans=provisional[index]["spans"],
            source_sha256=document.source_sha256,
            confidence=provisional[index]["candidate"].confidence,
            parent_id=provisional[index]["parent_id"],
            child_ids=tuple(children[node_ids[index]]),
        )
        for index in canonical_order
    )
    # Page nodes make front matter and unnumbered material searchable without
    # treating the page number as a publisher's clause number.
    if labelled_lines is not None:
        nodes += tuple(
            StandardNode(
                document.document_id, NodeKind.PAGE, str(page.number), f"Page {page.number}",
                (SourceSpan(document.document_id, page.number, page.number, page.start_offset,
                            page.end_offset, _sha256(page.text)),),
                document.source_sha256, 1.0,
            )
            for page in page_records if page.text.strip()
        )
    return StructureAnalysis(
        document=document,
        text=text,
        detected=detected,
        occurrences=tuple(occurrences),
        nodes=nodes,
        diagnostics=tuple(diagnostics),
    )
