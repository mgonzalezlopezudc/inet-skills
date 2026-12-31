"""Conservative definitions and cross-references over canonical structure."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Iterable, Mapping

try:
    from . import editions
    from .model import (
        CrossReference,
        NodeKind,
        ReferenceStatus,
        SourceSpan,
        StandardNode,
        normalize_node_label,
        reference_display_text,
    )
    from .structure import (
        DiagnosticSeverity,
        ITU_SECTION_NUMBER,
        StructureAnalysis,
        StructureDiagnostic,
    )
except ImportError:
    import editions
    from model import (
        CrossReference,
        NodeKind,
        ReferenceStatus,
        SourceSpan,
        StandardNode,
        normalize_node_label,
        reference_display_text,
    )
    from structure import (
        DiagnosticSeverity,
        ITU_SECTION_NUMBER,
        StructureAnalysis,
        StructureDiagnostic,
    )


CLAUSE_LABEL_PATTERN = r"\d{1,2}(?:\.\d+){1,8}"
EXPLICIT_CLAUSE_RE = re.compile(
    r"\b(?:Clause|Subclause)[ \t]+"
    r"(?P<label>\d{1,2}(?:\.\d+){0,8})",
    re.IGNORECASE,
)
EXPLICIT_TABLE_RE = re.compile(
    r"\bTable[ \t]+(?P<label>(?:[A-Z]{1,2}|\d+)-\d+[A-Za-z]?)",
    re.IGNORECASE,
)
EXPLICIT_FIGURE_RE = re.compile(
    r"\bFigure[ \t]+(?P<label>(?:[A-Z]{1,2}|\d+)-\d+[A-Za-z]?)",
    re.IGNORECASE,
)
EXPLICIT_ANNEX_RE = re.compile(
    r"\b[Aa][Nn][Nn][Ee][Xx][ \t]+(?P<label>[A-Z]{1,2}(?:\.\d+)*)(?!\w|\.\d)",
)
ISO_OBJECT_LABEL = r"(?:[A-Z]\.)?\d{1,3}(?!\w|\.\d)"
ISO_FORMULA_LABEL = rf"\({ISO_OBJECT_LABEL}\)"
ISO_OBJECT_REFERENCE_RE = re.compile(
    rf"\b(?:(?P<name>Tables?|Figures?)\s+(?P<object>{ISO_OBJECT_LABEL})"
    rf"|Formula(?:e|s)?\s+(?P<formula>{ISO_FORMULA_LABEL}))",
    re.IGNORECASE,
)
ISO_LIST_SEPARATOR = r"(?:\s*,\s*(?:and\s+)?|\s+and\s+|(?P<range>\s+to\s+))"
ISO_OBJECT_LIST_RE = re.compile(rf"{ISO_LIST_SEPARATOR}(?P<label>{ISO_OBJECT_LABEL})", re.IGNORECASE)
ISO_FORMULA_LIST_RE = re.compile(rf"{ISO_LIST_SEPARATOR}(?P<label>{ISO_FORMULA_LABEL})", re.IGNORECASE)
ISO_SUBCLAUSE_REFERENCE_RE = re.compile(
    r"\b(?:see|in|clauses?|subclauses?)\s+(?P<label>[A-Z](?:\.\d+)+)(?!\w|\.\d)",
    re.IGNORECASE,
)
ISO_DEFINITION_RE = re.compile(r"^3\.\d+\s*\n[ \t]*(?P<term>[^\n]+)\n\s*\S")
ISO_DEFINITION_ABBREVIATION_RE = re.compile(
    r"\n(?:[ \t]*\n)*[ \t]*(?P<abbreviation>[A-Z][A-Z0-9]+)[ \t]*\n[ \t]*\S",
)
ITU_CLAUSE_REFERENCE_RE = re.compile(rf"(?<![\w.-])(A[1-8]-[ \t\n]*{ITU_SECTION_NUMBER})(?!\w|\.\d)")
ITU_SHORT_CLAUSE_RE = re.compile(r"§+[ \t\n]*(\d+(?:\.[ \t]*\d+)+)(?!\w|\.\d)")
ITU_OBJECT_NUMBER = r"\d{1,3}(?!\w|[.-]\d)"
ITU_OBJECT_REFERENCE_RE = re.compile(
    rf"\b(?P<name>annex(?:es)?|tables?|figures?|figs?\.?)[ \t\n]+"
    rf"(?:(?P<prefixed>A[1-8]-[ \t\n]*{ITU_SECTION_NUMBER})(?!\w|\.\d)|(?P<number>{ITU_OBJECT_NUMBER}))",
    re.IGNORECASE,
)
ITU_OBJECT_LIST_RE = re.compile(
    rf"(?:[ \t]*,[ \t\n]*(?:and[ \t\n]+)?|[ \t\n]+(?:and|(?P<range>to|through))[ \t\n]+)"
    rf"(?P<number>{ITU_OBJECT_NUMBER})", re.IGNORECASE,
)
ITU_RECOMMENDATION = r"(?:Rec(?:ommendation)?\.?\s+)?ITU-R\s+M\.\d+(?:-\d+)?"
ITU_QUALIFIER_BEFORE_RE = re.compile(rf"({ITU_RECOMMENDATION}|COMSAR\.\S+(?:\s+\d+)?)\s*[,:(]?\s*(?:§+\s*)?$", re.IGNORECASE)
ITU_QUALIFIER_AFTER_RE = re.compile(rf"^\s+(?:of|in)\s+({ITU_RECOMMENDATION})", re.IGNORECASE)
# Keep keywords case-insensitive, but require uppercase appendix letters so
# prose such as "in this chapter a glitch" cannot create a link to Appendix A.
FLEXRAY_CLAUSE_LABEL = r"(?:\d+|(?-i:[A-Z]))(?:\.\d+)*(?!\w|\.\d)"
FLEXRAY_REFERENCE_OBJECT_LABEL = r"(?:[A-Z0-9]+-(?:[ \t]*\n[ \t]*)?)?\d+[A-Za-z]?(?!\w|\.\d|-\s*\d)"
FLEXRAY_REFERENCE_PATTERNS = tuple(
    (re.compile(rf"\b(?P<kind>{kind})\s+(?P<label>{label})", re.IGNORECASE),
     re.compile(label, re.IGNORECASE), target_kind)
    for kind, label, target_kind in (
        (r"sections?|chapters?|appendix|clauses?", FLEXRAY_CLAUSE_LABEL, NodeKind.CLAUSE),
        (r"tables?", FLEXRAY_REFERENCE_OBJECT_LABEL, NodeKind.TABLE),
        (r"figures?|figs?\.", FLEXRAY_REFERENCE_OBJECT_LABEL, NodeKind.FIGURE),
    )
)
FLEXRAY_LIST_SEPARATOR_RE = re.compile(
    r"[ \t]*,[ \t\n]*(?:and[ \t\n]+)?|(?P<conjunction>\.?[ \t\n]+and[ \t\n]+)|[ \t\n]+(?:to|through)[ \t\n]+",
    re.IGNORECASE,
)
FLEXRAY_DOCUMENT_IDS = {
    "PS10": "flexray-protocol-3.0.1",
    "EPL10": "flexray-epl-3.0.1",
    "PCTS10": "flexray-protocol-conformance-3.0.1",
    "EPLAN10": None,
    "PLCT10": None,
}
FLEXRAY_CITATION = r"\[(?P<citation>" + "|".join(FLEXRAY_DOCUMENT_IDS) + r")\]"
FLEXRAY_CITATION_RE = re.compile(FLEXRAY_CITATION)
FLEXRAY_BEFORE_RE = re.compile(
    rf"{FLEXRAY_CITATION}(?:[ \t]*[,:(]?[ \t]*|\s+describes\s+in\s+its\s+)\Z",
    re.IGNORECASE,
)
FLEXRAY_TITLE_CITATIONS = {
    "protocol specification": "PS10",
    "electrical physical layer specification": "EPL10",
    "protocol conformance test specification": "PCTS10",
    "electrical physical layer application notes": "EPLAN10",
    "electrical physical layer conformance test specification": "PLCT10",
}
FLEXRAY_TITLES = "|".join(r"\s+".join(title.split()) for title in FLEXRAY_TITLE_CITATIONS)
FLEXRAY_AFTER_RE = re.compile(
    rf"^\s+(?:(?:of|in)\s+)?"
    rf"(?:(?:the\s+)?(?:FlexRay(?:\s+Communications\s+System)?\s+)?"
    rf"(?P<title>{FLEXRAY_TITLES})(?:\s+Version\s+3\.0\.1)?\s+)?"
    rf"\(?{FLEXRAY_CITATION}",
    re.IGNORECASE,
)
FLEXRAY_CELL_CITATION_RE = re.compile(
    rf"^[ \t]+(?:in|of)[ \t]{{3,}}\S[^\n]*\n(?P<indent>[ \t]+){FLEXRAY_CITATION}",
    re.IGNORECASE,
)
FLEXRAY_COLUMN_GAP_RE = re.compile(r"[ \t]{3,}")
FLEXRAY_PS_REFERENCE_HEADER_RE = re.compile(
    r"(?:^|(?<=\f))[ \t]*PS3\.0\.1[ \t]*\n(?P<header>Parameter[ \t]+(?P<ref>ref\.)[ \t]+"
    r"(?P<next_column>Earliest visible)[ \t]+Max\. delay in CHI[ \t]+Remarks)[ \t]*$",
    re.MULTILINE,
)
FLEXRAY_TABLE_CLAUSE_RE = re.compile(r"(?<!\S)\d+(?:\.\d+)+(?!\S)")
ETSI_OBJECT_LABEL = r"(?:[A-Z]\.)?\d+(?:-\d+[A-Za-z]?)?(?!\w|[.-]\d)"
ETSI_TABLE_RE = re.compile(rf"\bTable\s+(?P<label>{ETSI_OBJECT_LABEL})", re.IGNORECASE)
ETSI_FIGURE_RE = re.compile(rf"\bFigure\s+(?P<label>{ETSI_OBJECT_LABEL})", re.IGNORECASE)
ETSI_EQUATION_RE = re.compile(r"\bEquation\s+(?P<label>\d+)\b", re.IGNORECASE)
ETSI_BIBLIOGRAPHY_RE = re.compile(r"\[(?P<label>(?:i\.)?\d+)\]")
ETSI_DESIGNATION = (
    r"ETSI\s+(?P<family>EN|TS|TR)\s+(?P<number>\d{3}\s+\d{3}(?:-\d+)*)"
    r"(?:\s+V(?P<version>\d+(?:\.\d+){2}))?"
)
ETSI_BIBLIOGRAPHY_TOKEN = r"\[(?P<bibliography>(?:i\.)?\d+)\]"
ETSI_OBJECT_SERIES = (
    r"(?:\s*[,]?\s*(?:and\s+)?(?:(?:clauses?|subclauses?|tables?|figures?|annex(?:es)?)"
    r"\s+[A-Z0-9][A-Z0-9.-]*|\d+(?:\.\d+)+))*"
)
ETSI_QUALIFIER_BEFORE_RE = re.compile(
    rf"{ETSI_DESIGNATION}(?:\s+{ETSI_BIBLIOGRAPHY_TOKEN})?"
    rf"{ETSI_OBJECT_SERIES}\s*[,:(]?\s*(?:and\s+)?$", re.IGNORECASE
)
ETSI_QUALIFIER_AFTER_RE = re.compile(
    rf"^{ETSI_OBJECT_SERIES}\s+(?:of|in)\s+{ETSI_DESIGNATION}"
    rf"(?:\s+{ETSI_BIBLIOGRAPHY_TOKEN})?", re.IGNORECASE
)
ETSI_OBJECT_CITATION_AFTER_RE = re.compile(rf"^\s+{ETSI_BIBLIOGRAPHY_TOKEN}")
ETSI_DESIGNATION_RE = re.compile(ETSI_DESIGNATION, re.IGNORECASE)
ETSI_CLAUSE_RE = re.compile(
    r"\b(?:clauses?|subclauses?)\s+(?P<label>(?:\d{1,2}|[A-Z](?=\.\d))(?:\.\d+)*)"
    r"(?!\w|\.\d)", re.IGNORECASE
)
CLAUSE_REFERENCE_CUES = (
    r"see|defined in|described in|specified in|according to|procedures? (?:in|of)|rules? (?:in|of)"
)
CUE_REFERENCE_RE = re.compile(
    rf"\b(?:{CLAUSE_REFERENCE_CUES})\s+"
    rf"(?P<series>{CLAUSE_LABEL_PATTERN}"
    rf"(?:\s*,\s*(?:and\s+)?{CLAUSE_LABEL_PATTERN})*)",
    re.IGNORECASE,
)
CLAUSE_LABEL_RE = re.compile(CLAUSE_LABEL_PATTERN)
JANUS_CLAUSE_TOKEN = rf"{CLAUSE_LABEL_PATTERN}(?:-\d+)?"
JANUS_CLAUSE_TOKEN_RE = re.compile(JANUS_CLAUSE_TOKEN)
JANUS_CLAUSE_CITATION_RE = re.compile(
    rf"\b(?:{CLAUSE_REFERENCE_CUES})\s+(?P<series>{JANUS_CLAUSE_TOKEN})", re.IGNORECASE,
)
# Printed paragraph locators and their complete physical extent in Edition A v2.
JANUS_PARAGRAPHS = {
    "2.1.7.2": ("2.1.7", 22, 23),
    "2.1.7.3": ("2.1.7", 23, 23),
    "2.2.3-2": ("2.2.3", 28, 28),
}
ISO_CLAUSE_LABEL = rf"(?:{CLAUSE_LABEL_PATTERN}|[A-Z](?:\.\d+)+)"
ISO_CLAUSE_TOKEN = rf"{ISO_CLAUSE_LABEL}(?!\w|\.\d)"
ISO_CLAUSE_TOKEN_RE = re.compile(ISO_CLAUSE_TOKEN, re.IGNORECASE)
ISO_CLAUSE_CUES = CLAUSE_REFERENCE_CUES.replace(" ", r"\s+")
ISO_CLAUSE_CITATION_RE = re.compile(
    rf"\b(?:{ISO_CLAUSE_CUES}|shown\s+in|given\s+in|as\s+in"
    r"|see\s+suspend\s+transmission\s+in|specification\s+of\s+FBFF\s+in)\s+"
    rf"(?P<series>{ISO_CLAUSE_TOKEN}"
    rf"(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+)(?:in\s+)?{ISO_CLAUSE_TOKEN})*)",
    re.IGNORECASE,
)
ISO_TERM_REFERENCE_RE = re.compile(r"\((?P<label>3\.\d{1,2})\)")
ISO_CLAUSE_SUBJECT_RE = re.compile(
    rf"(?<![\w.])(?P<label>{ISO_CLAUSE_LABEL})"
    r"(?=\s+(?:specifies|describes|defines)\b)",
    re.IGNORECASE,
)
ISO_RULE_REFERENCE_RE = re.compile(
    rf"\brules?\s+[a-z]\)\s+(?:in|of)\s+(?P<label>{ISO_CLAUSE_LABEL})(?!\w|\.\d)",
    re.IGNORECASE,
)
ISO_CLAUSE_COLUMN_HEADER_RE = re.compile(r"^.*[ \t]{3,}Described in subclause[ \t]*$", re.MULTILINE)
ISO_CLAUSE_COLUMN_ROW_RE = re.compile(
    rf"^[ \t]*\S.*[ \t]{{3,}}(?P<label>{ISO_CLAUSE_LABEL})[ \t]*$", re.MULTILINE,
)
STANDARD_DESIGNATION = (
    r"(?:IEEE(?:[ \t]+Std)?[ \t]+\d+(?:\.\d+)*[a-zA-Z]*(?:[-\u2010\u2011]\s*\d{4})?"
    r"|ISO(?:/IEC)?[ \t]+\d+(?:-\d+)*(?::\d{4})?"
    r"|IEC[ \t]+\d+(?:-\d+)*(?::\d{4})?|(?:IETF[ \t]+)?RFC[ \t]+\d+)"
)
EXTERNAL_BEFORE_RE = re.compile(
    rf"(?P<document>{STANDARD_DESIGNATION})[ \t]*[,:(]?[ \t]*$",
    re.IGNORECASE,
)
EXTERNAL_AFTER_RE = re.compile(
    rf"^[ \t]+(?:of|in)[ \t]+(?P<document>{STANDARD_DESIGNATION})",
    re.IGNORECASE,
)
MEASUREMENT_AFTER_RE = re.compile(
    r"^[ \t]*(?:GHz|MHz|kHz|Hz|THz|dB(?:m|i)?|Mb/s|Gb/s|kb/s|ms|"
    r"[\u00b5\u03bc]s|ns|ps|TU|V|mV|A|mA|W|mW|m|cm|mm)(?![-\w])",
)
DEFINITION_RE = re.compile(
    r"^(?P<leading>[ \t]*)(?P<term>[^\n:][^:]{0,239}?):[ \t]+"
    r"(?P<body>\S.*)$",
    re.DOTALL,
)
NON_TERM_RE = re.compile(
    r"^(?:NOTE(?:\s+\d+)?|IEEE Std|For the purposes|Change the following|"
    r"\d+\.?\s|Copyright|Part 11)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _PageOffset:
    number: int
    start: int
    end: int


@dataclass(frozen=True)
class _ReferenceCandidate:
    raw_text: str
    target_kind: NodeKind
    target_label: str
    start: int
    end: int
    unsafe_reason: str | None = None
    etsi_designation: tuple[str, str | None] | None = None
    flexray_citation: str | None = None
    range_implied: bool = False
    qualified_document: str | None = None
    undated: bool = False


def _etsi_identity(designation: re.Match) -> tuple[str, str | None]:
    family = designation.group("family").lower()
    number = "".join(designation.group("number").split())
    return f"etsi-{family}-{number}", designation.group("version")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _page_offsets(analysis: StructureAnalysis) -> tuple[_PageOffset, ...]:
    page_texts = analysis.text.split("\f")
    page_numbers = tuple(analysis.document.page_numbers)
    if len(page_texts) != len(page_numbers):
        raise ValueError(
            f"{analysis.document.document_id}: canonical text/page count mismatch"
        )
    result = []
    offset = 0
    for index, (number, text) in enumerate(zip(page_numbers, page_texts)):
        if index:
            offset += 1
        result.append(_PageOffset(number=number, start=offset, end=offset + len(text)))
        offset += len(text)
    return tuple(result)


def _source_span(
    analysis: StructureAnalysis,
    pages: tuple[_PageOffset, ...],
    start: int,
    end: int,
) -> SourceSpan:
    if not 0 <= start < end <= len(analysis.text):
        raise ValueError("semantic source span is outside canonical text")
    start_page = next((page for page in pages if page.start <= start < page.end), None)
    end_page = next((page for page in pages if page.start <= end - 1 < page.end), None)
    if start_page is None or end_page is None:
        raise ValueError("semantic source span overlaps a page separator")
    return SourceSpan(
        document_id=analysis.document.document_id,
        pdf_page_start=start_page.number,
        pdf_page_end=end_page.number,
        start_offset=start,
        end_offset=end,
        text_sha256=_sha256(analysis.text[start:end]),
    )


def _paragraphs(text: str, start: int, end: int):
    cursor = start
    while cursor < end:
        while cursor < end and text[cursor] in "\r\n":
            cursor += 1
        if cursor >= end:
            break
        match = re.search(r"\n[ \t]*\n", text[cursor:end])
        paragraph_end = end if match is None else cursor + match.start()
        yield cursor, paragraph_end, text[cursor:paragraph_end]
        cursor = end if match is None else cursor + match.end()


def _definition_nodes(
    analysis: StructureAnalysis,
) -> tuple[StructureAnalysis, tuple[StructureDiagnostic, ...]]:
    pages = _page_offsets(analysis)
    is_etsi = analysis.document.document_id.startswith("etsi-")
    is_iso = analysis.document.document_id == "iso-11898-1-2024"
    definition_parents = tuple(
        node
        for node in analysis.nodes
        if node.kind == NodeKind.CLAUSE
        and node.label.startswith("3.")
        and (is_iso or "definition" in node.title.casefold() or (is_etsi and node.title.casefold() == "terms"))
    )
    candidates: list[tuple[str, SourceSpan, str]] = []
    for parent in definition_parents:
        for parent_span in parent.source_spans:
            if is_iso:
                text = analysis.text[parent_span.start_offset:parent_span.end_offset].rstrip()
                if match := ISO_DEFINITION_RE.match(text):
                    term = normalize_node_label(match["term"])
                    span = _source_span(
                        analysis, pages, parent_span.start_offset + match.start("term"),
                        parent_span.start_offset + len(text),
                    )
                    candidates.append((term, span, parent.node_id))
                    if abbreviation := ISO_DEFINITION_ABBREVIATION_RE.match(text, match.end("term")):
                        candidates.append((abbreviation["abbreviation"], span, parent.node_id))
                continue
            for start, end, paragraph in _paragraphs(
                analysis.text, parent_span.start_offset, parent_span.end_offset
            ):
                match = DEFINITION_RE.fullmatch(paragraph.rstrip())
                if match is None:
                    continue
                term = " ".join(match.group("term").split())
                if (
                    not term
                    or not (term[0].isalpha() or (
                        is_etsi and re.match(r"\d+-[a-z]", term, re.IGNORECASE)
                    ))
                    or NON_TERM_RE.match(term)
                    or any(character in term for character in ".?!;")
                ):
                    continue
                source_start = start + match.start("term")
                source_end = start + len(paragraph.rstrip())
                span = _source_span(analysis, pages, source_start, source_end)
                candidates.append((normalize_node_label(term), span, parent.node_id))

    by_term: dict[str, list[tuple[str, SourceSpan, str]]] = defaultdict(list)
    for candidate in candidates:
        by_term[candidate[0].casefold()].append(candidate)

    diagnostics = []
    definitions = []
    for duplicate_key, grouped in by_term.items():
        if len(grouped) != 1:
            diagnostics.append(
                StructureDiagnostic(
                    code="ambiguous-definition",
                    severity=DiagnosticSeverity.ERROR,
                    message=(
                        f"definition term {grouped[0][0]!r} has {len(grouped)} "
                        "source entries and was not canonicalized"
                    ),
                    document_id=analysis.document.document_id,
                    span=grouped[0][1],
                )
            )
            continue
        term, span, parent_id = grouped[0]
        definitions.append(
            StandardNode(
                document_id=analysis.document.document_id,
                kind=NodeKind.DEFINITION,
                label=term,
                title=term,
                source_spans=(span,),
                source_sha256=analysis.document.source_sha256,
                confidence=0.98,
                parent_id=parent_id,
            )
        )

    added_children: dict[str, list[str]] = defaultdict(list)
    for definition in definitions:
        added_children[definition.parent_id].append(definition.node_id)
    updated_nodes = []
    for node in analysis.nodes:
        child_ids = added_children.get(node.node_id)
        updated_nodes.append(
            replace(node, child_ids=node.child_ids + tuple(child_ids))
            if child_ids
            else node
        )
    updated_nodes.extend(definitions)
    updated_nodes.sort(
        key=lambda node: (
            node.source_spans[0].start_offset,
            0 if node.kind == NodeKind.CLAUSE else 1,
            node.node_id,
        )
    )
    return (
        replace(
            analysis,
            nodes=tuple(updated_nodes),
            diagnostics=analysis.diagnostics + tuple(diagnostics),
        ),
        tuple(diagnostics),
    )


def _unsafe_reference_reason(
    analysis: StructureAnalysis, start: int, end: int, kind: NodeKind, label: str
) -> str | None:
    text = analysis.text
    before = text[max(0, start - 80) : start]
    after = text[end : min(len(text), end + 80)]
    if analysis.document.document_id == "ieee8021dg-2025":
        # Table 1-1 qualifies external targets, including [Q] Annex F and Annex L of [Q].
        shorthand = r"\[(?:AC|AE|BA|CB|CBdb|DC|Q|B\d+|802(?:\.3)?)\]"
        if re.search(shorthand + r"\s*$", before) or re.match(r"^\s+of\s+" + shorthand, after):
            return "reference is qualified by an external standards document"
    qualifier = EXTERNAL_BEFORE_RE.search(before) or EXTERNAL_AFTER_RE.match(after)
    if qualifier:
        designation = re.sub(r"\s+", " ", qualifier.group("document"))
        ieee = re.fullmatch(
            r"IEEE(?: Std)? (?P<number>\d+(?:\.\d+)*[a-zA-Z]*)(?:[-\u2010\u2011] ?(?P<year>\d{4}))?",
            designation, re.IGNORECASE,
        )
        if not (
            ieee
            and (
                "ieee" + ieee.group("number").replace(".", "").lower()
                + "-" + (ieee.group("year") or analysis.document.revision)
            ) in (analysis.document.document_id, *analysis.document.amends)
        ):
            return "reference is qualified by an external standards document"
    if kind == NodeKind.CLAUSE and label.count(".") == 1 and MEASUREMENT_AFTER_RE.match(after):
        return "numeric token is followed by a measurement unit"
    return None


def _flexray_citation_after(text: str, start: int, end: int) -> re.Match | None:
    after = FLEXRAY_AFTER_RE.match(text[end:])
    if after:
        return after

    # Poppler lays out an entire table row before the next line of a cell.
    # Accept a wrapped qualifier when it resumes at the source cell's column.
    cell_citation = FLEXRAY_CELL_CITATION_RE.match(text[end:])
    if not cell_citation or "\n" in text[start:end]:
        return None
    line_start = max(text.rfind("\n", 0, start), text.rfind("\f", 0, start)) + 1
    column_gaps = tuple(FLEXRAY_COLUMN_GAP_RE.finditer(text, line_start, start))
    if column_gaps and column_gaps[-1].end() - line_start == len(cell_citation.group("indent")):
        return cell_citation
    return None


def _flexray_table_references(text: str, offset: int) -> Iterable[_ReferenceCandidate]:
    # PCTS10 labels the protocol-reference column of its CHI delay table on
    # each page. Match that header before reading clause numbers in its rows.
    for header in FLEXRAY_PS_REFERENCE_HEADER_RE.finditer(text):
        header_start = header.start("header")
        reference_column = header.start("ref") - header_start
        next_column = header.start("next_column") - header_start
        row_offset = header.end() + 1
        for line in text[row_offset:].split("\f", 1)[0].split("\n"):
            if not line.strip():
                break
            for label in FLEXRAY_TABLE_CLAUSE_RE.finditer(line):
                if label.start() < reference_column + len("ref.") and reference_column < label.end() <= next_column:
                    yield _ReferenceCandidate(
                        raw_text=label.group(), target_kind=NodeKind.CLAUSE, target_label=label.group(),
                        start=offset + row_offset + label.start(), end=offset + row_offset + label.end(),
                        flexray_citation="PS10",
                    )
            row_offset += len(line) + 1


def _flexray_references(
    analysis: StructureAnalysis, node: StandardNode, text: str, offset: int,
) -> Iterable[_ReferenceCandidate]:
    explicit = {
        match.start(): (match, label_pattern, target_kind)
        for pattern, label_pattern, target_kind in FLEXRAY_REFERENCE_PATTERNS
        for match in pattern.finditer(text)
    }
    qualified_citations = set()
    covered_end = 0
    for start, (match, label_pattern, target_kind) in sorted(explicit.items()):
        if start < covered_end:
            continue
        first_label = normalize_node_label("".join(match.group("label").split()))
        if not start and node.kind == target_kind and node.label.casefold() == first_label.casefold():
            continue

        labels = [(match.start(), match.end(), first_label, target_kind)]
        while separator := FLEXRAY_LIST_SEPARATOR_RE.match(text, labels[-1][1]):
            next_start = separator.end()
            if next_start in explicit:
                match, label_pattern, target_kind = explicit[next_start]
                additional = match
                raw_label = match.group("label")
            else:
                plural = match.group("kind").lower().rstrip(".").endswith("s")
                if not (plural or (target_kind == NodeKind.CLAUSE and separator.group("conjunction"))):
                    break
                additional = label_pattern.match(text, next_start)
                if additional is None:
                    break
                raw_label = additional.group()
            label = normalize_node_label("".join(raw_label.split()))
            labels.append((additional.start(), additional.end(), label, target_kind))

        before_start = max(0, start - 40)
        covered_end = labels[-1][1]
        before = FLEXRAY_BEFORE_RE.search(text[before_start:start])
        after = _flexray_citation_after(text, start, covered_end)
        citation = None
        qualifier_error = None
        if before or after:
            citation = (after or before).group("citation").upper()
            if before:
                qualified_citations.add(before_start + before.start("citation") - 1)
            if after:
                qualified_citations.add(covered_end + after.start("citation") - 1)
            if before and after and before.group("citation").upper() != citation:
                citation = None
                qualifier_error = "conflicting FlexRay document citations"
            elif after and (title := after.groupdict().get("title")):
                if FLEXRAY_TITLE_CITATIONS[" ".join(title.lower().split())] != citation:
                    citation = None
                    qualifier_error = "FlexRay document title disagrees with its citation"

        for label_start, label_end, label, kind in labels:
            yield _ReferenceCandidate(
                raw_text=reference_display_text(analysis.document.document_id, text[label_start:label_end]),
                target_kind=kind, target_label=label, start=offset + label_start, end=offset + label_end,
                unsafe_reason=qualifier_error or _unsafe_reference_reason(
                    analysis, offset + label_start, offset + label_end, kind, label,
                ),
                flexray_citation=citation,
            )

    for citation in FLEXRAY_CITATION_RE.finditer(text):
        if citation.start() in qualified_citations:
            continue
        label = citation.group("citation")
        yield _ReferenceCandidate(
            raw_text=citation.group(), target_kind=NodeKind.BIBLIOGRAPHY, target_label=label,
            start=offset + citation.start(), end=offset + citation.end(),
            unsafe_reason=None if FLEXRAY_DOCUMENT_IDS[label] else f"{label} is outside the indexed document set",
        )


def _itu_references(
    analysis: StructureAnalysis, node: StandardNode, text: str, offset: int,
) -> Iterable[_ReferenceCandidate]:
    def candidate(
        start: int, end: int, kind: NodeKind, label: str,
        *, series: tuple[int, int] | None = None, external_label: str | None = None,
        range_implied: bool = False,
    ) -> _ReferenceCandidate:
        first, last = series or (start, end)
        before = text[max(0, first - 80):first]
        after = text[last:last + 80]
        qualifier = ITU_QUALIFIER_BEFORE_RE.search(before) or ITU_QUALIFIER_AFTER_RE.match(after)
        reason = _unsafe_reference_reason(analysis, offset + first, offset + last, kind, label)
        if qualifier and not re.search(r"\bM\.1371-6$", qualifier.group(1), re.IGNORECASE):
            reason = "reference is qualified by an external standards document"
        return _ReferenceCandidate(
            raw_text=reference_display_text(analysis.document.document_id, text[start:end]),
            target_kind=kind, target_label=external_label if reason and external_label else label,
            start=offset + start, end=offset + end, unsafe_reason=reason,
            range_implied=range_implied,
        )

    object_matches = tuple(ITU_OBJECT_REFERENCE_RE.finditer(text))
    prefixed_object_starts = {
        match.start("prefixed") for match in object_matches if match.group("prefixed")
    }
    for match in ITU_CLAUSE_REFERENCE_RE.finditer(text):
        if match.start() in prefixed_object_starts:
            continue
        label = "".join(match.group().split())
        if match.start() == 0 and node.kind == NodeKind.CLAUSE and node.label == label:
            continue
        yield candidate(match.start(), match.end(), NodeKind.CLAUSE, label)

    # Table 42 labels its numeric section column as references to Annex 7.
    # Elsewhere abbreviated section numbers take the enclosing annex.
    section_label = (
        node.label if node.kind == NodeKind.CLAUSE else (node.parent_id or "").rsplit(":", 1)[-1]
    )
    annex_match = re.match(r"A[1-8](?=-|$)", section_label)
    annex = "A7" if node.kind == NodeKind.TABLE and node.label == "42" else (
        annex_match.group() if annex_match else None
    )
    for match in ITU_SHORT_CLAUSE_RE.finditer(text):
        number = "".join(match.group(1).split())
        label = f"{annex}-{number}" if annex else number
        yield candidate(match.start(), match.end(), NodeKind.CLAUSE, label, external_label=number)

    for match in object_matches:
        name = match.group("name").lower().rstrip(".")
        kind = NodeKind.CLAUSE if name.startswith("annex") else (
            NodeKind.TABLE if name.startswith("table") else NodeKind.FIGURE
        )
        if prefixed := match.group("prefixed"):
            label = "".join(prefixed.split()).upper()
            yield candidate(match.start(), match.end(), kind, label)
            continue
        prefix = "A" if kind == NodeKind.CLAUSE else ""
        items = [match]
        if name.endswith("s"):
            while following := ITU_OBJECT_LIST_RE.match(text, items[-1].end()):
                items.append(following)
        series = match.start(), items[-1].end()
        for first, last in zip(items, items[1:]):
            if last.group("range"):
                for number in range(int(first.group("number")) + 1, int(last.group("number"))):
                    yield candidate(
                        first.start(), last.end(), kind, prefix + str(number),
                        series=series, range_implied=True,
                    )
        for item in items:
            label = prefix + item.group("number")
            start = item.start() if item is match else item.start("number")
            if start == 0 and node.kind == kind and node.label == label:
                continue
            yield candidate(start, item.end(), kind, label, series=series)


def _iso_object_references(
    analysis: StructureAnalysis, node: StandardNode, text: str, offset: int,
) -> Iterable[_ReferenceCandidate]:
    for match in ISO_OBJECT_REFERENCE_RE.finditer(text):
        if name := match["name"]:
            kind = NodeKind.TABLE if name.lower().startswith("table") else NodeKind.FIGURE
            first_label = match["object"].upper()
            following_pattern = ISO_OBJECT_LIST_RE
        else:
            kind = NodeKind.EQUATION
            first_label = match["formula"].strip("()")
            following_pattern = ISO_FORMULA_LIST_RE
        if match.start() == 0 and node.kind == kind and node.label == first_label:
            continue

        items = [(first_label, match.start(), match.end(), False)]
        while following := following_pattern.match(text, items[-1][2]):
            label = following["label"].strip("()").upper()
            items.append((label, following.start("label"), following.end(), bool(following["range"])))
        unsafe_reason = _unsafe_reference_reason(
            analysis, offset + match.start(), offset + items[-1][2], kind, first_label,
        )
        for index, (label, start, end, is_range) in enumerate(items):
            if is_range:
                previous_label, previous_start, _, _ = items[index - 1]
                prefix, _, number = label.rpartition(".")
                previous_prefix, _, previous_number = previous_label.rpartition(".")
                if prefix == previous_prefix:
                    for interior in range(int(previous_number) + 1, int(number)):
                        target = f"{prefix}.{interior}" if prefix else str(interior)
                        yield _ReferenceCandidate(
                            raw_text=reference_display_text(analysis.document.document_id, text[previous_start:end]),
                            target_kind=kind, target_label=target,
                            start=offset + previous_start, end=offset + end,
                            unsafe_reason=unsafe_reason, range_implied=True,
                        )
            yield _ReferenceCandidate(
                raw_text=reference_display_text(analysis.document.document_id, text[start:end]),
                target_kind=kind, target_label=label,
                start=offset + start, end=offset + end, unsafe_reason=unsafe_reason,
            )


def _iso_clause_column_references(text: str, offset: int) -> Iterable[_ReferenceCandidate]:
    header = ISO_CLAUSE_COLUMN_HEADER_RE.search(text)
    if header is None:
        return
    # Read consecutive rows under the explicit clause-reference column.
    cursor = header.end()
    while text[cursor:cursor + 1] == "\n":
        row = ISO_CLAUSE_COLUMN_ROW_RE.match(text, cursor + 1)
        if row is None:
            break
        yield _ReferenceCandidate(
            raw_text=row["label"], target_kind=NodeKind.CLAUSE, target_label=row["label"],
            start=offset + row.start("label"), end=offset + row.end("label"),
        )
        cursor = row.end()


def _reference_candidates(
    analysis: StructureAnalysis,
    node: StandardNode,
    bibliography: Mapping[str, tuple[str, str | None]],
) -> tuple[_ReferenceCandidate, ...]:
    candidates = []
    explicit_patterns = (
        (EXPLICIT_CLAUSE_RE, NodeKind.CLAUSE),
        (EXPLICIT_TABLE_RE, NodeKind.TABLE),
        (EXPLICIT_FIGURE_RE, NodeKind.FIGURE),
        (EXPLICIT_ANNEX_RE, NodeKind.CLAUSE),
    )
    is_etsi = analysis.document.document_id.startswith("etsi-")
    is_flexray = analysis.document.document_id.startswith("flexray-")
    is_iso = analysis.document.document_id == "iso-11898-1-2024"
    if analysis.document.document_id.startswith("itu-r-"):
        return tuple(sorted(
            (reference for span in node.source_spans for reference in _itu_references(
                analysis, node, analysis.text[span.start_offset:span.end_offset], span.start_offset,
            )),
            key=lambda reference: (reference.start, reference.end),
        ))
    if analysis.document.document_id == "anep-87-a-v2":
        explicit_patterns = (
            (re.compile(r"\bChapter\s+(?P<label>[123])\b"), NodeKind.CLAUSE),
            (re.compile(r"\bAnnexes\s+(?P<label>[A-E])\b"), NodeKind.CLAUSE),
            (re.compile(r"(?<=Annexes B & )(?P<label>C)\b"), NodeKind.CLAUSE),
            (re.compile(r"\b(?:sub)?section\s+(?P<label>[12](?:\.\d+)+)", re.I), NodeKind.CLAUSE),
            (re.compile(r"\bTable\s+(?P<label>[IVXL]+)\b"), NodeKind.TABLE),
            (re.compile(r"\b(?:Figure|Fig\.)\s+(?P<label>[IVXL]+)\b"), NodeKind.FIGURE),
            (EXPLICIT_ANNEX_RE, NodeKind.CLAUSE),
        )
    elif is_etsi:
        explicit_patterns = (
            (ETSI_CLAUSE_RE, NodeKind.CLAUSE),
            (ETSI_TABLE_RE, NodeKind.TABLE),
            (ETSI_FIGURE_RE, NodeKind.FIGURE),
            (EXPLICIT_ANNEX_RE, NodeKind.CLAUSE),
            (ETSI_EQUATION_RE, NodeKind.EQUATION),
            (ETSI_BIBLIOGRAPHY_RE, NodeKind.BIBLIOGRAPHY),
        )
    elif is_flexray:
        explicit_patterns = ()
    elif is_iso:
        explicit_patterns = (
            (EXPLICIT_CLAUSE_RE, NodeKind.CLAUSE),
            (ISO_SUBCLAUSE_REFERENCE_RE, NodeKind.CLAUSE),
            (ISO_RULE_REFERENCE_RE, NodeKind.CLAUSE),
            (EXPLICIT_ANNEX_RE, NodeKind.CLAUSE),
            (ISO_CLAUSE_SUBJECT_RE, NodeKind.CLAUSE),
        )
        if node.kind == NodeKind.CLAUSE and node.label.startswith("3."):
            explicit_patterns += ((ISO_TERM_REFERENCE_RE, NodeKind.CLAUSE),)
    for node_span in node.source_spans:
        text = analysis.text[node_span.start_offset : node_span.end_offset]
        if is_flexray:
            candidates.extend(_flexray_references(analysis, node, text, node_span.start_offset))
            if analysis.document.document_id == FLEXRAY_DOCUMENT_IDS["PCTS10"]:
                candidates.extend(_flexray_table_references(text, node_span.start_offset))
        elif is_iso:
            candidates.extend(_iso_object_references(analysis, node, text, node_span.start_offset))
            if node.kind == NodeKind.TABLE and node.label == "C.1":
                candidates.extend(_iso_clause_column_references(text, node_span.start_offset))
        explicit_clauses = {}
        for pattern, target_kind in explicit_patterns:
            for match in pattern.finditer(text):
                if is_iso and target_kind == NodeKind.CLAUSE:
                    # Preserve the more explicit wording when two patterns
                    # find the same printed clause number.
                    label_span = match.span("label")
                    if label_span in explicit_clauses:
                        continue
                target_label = normalize_node_label(match.group("label"))
                absolute_start = node_span.start_offset + match.start()
                absolute_end = node_span.start_offset + match.end()
                if (
                    absolute_start == node_span.start_offset
                    and node.kind == target_kind
                    and node.label.casefold() == target_label.casefold()
                ):
                    continue
                etsi_designation = None
                unsafe_reason = None
                if target_kind != NodeKind.BIBLIOGRAPHY:
                    unsafe_reason = _unsafe_reference_reason(
                        analysis, absolute_start, absolute_end, target_kind, target_label
                    )
                if is_etsi and target_kind != NodeKind.BIBLIOGRAPHY:
                    before = text[max(0, match.start() - 100):match.start()]
                    after = text[match.end():match.end() + 100]
                    qualifier = (
                        ETSI_QUALIFIER_BEFORE_RE.search(before)
                        or ETSI_QUALIFIER_AFTER_RE.match(after)
                    )
                    if qualifier:
                        etsi_designation = _etsi_identity(qualifier)
                    citation = qualifier or ETSI_OBJECT_CITATION_AFTER_RE.match(after)
                    if citation and citation.group("bibliography"):
                        cited = bibliography.get(citation.group("bibliography"))
                        if cited is not None and etsi_designation is None:
                            etsi_designation = cited
                        elif cited is not None:
                            name, version = etsi_designation
                            if name != cited[0] or (version and cited[1] and version != cited[1]):
                                etsi_designation = None
                                unsafe_reason = "inline ETSI designation disagrees with the bibliography"
                            else:
                                etsi_designation = name, version or cited[1]
                        elif etsi_designation is None:
                            unsafe_reason = "object reference is qualified by a bibliography entry"
                if is_iso and target_kind == NodeKind.CLAUSE:
                    explicit_clauses[label_span] = len(candidates)
                candidates.append(
                    _ReferenceCandidate(
                        raw_text=reference_display_text(analysis.document.document_id, match.group()),
                        target_kind=target_kind,
                        target_label=target_label,
                        start=absolute_start,
                        end=absolute_end,
                        unsafe_reason=unsafe_reason,
                        etsi_designation=etsi_designation,
                    )
                )

        # This list omits "clause" before 5.3.7. Its full printed context and
        # target designation were checked in EN 303 797 V2.1.1, clause 5.1.
        if (analysis.document.document_id == "etsi-en-303797-v2.1.1"
                and _sha256(analysis.text) == "78763f0240c33069999283cc5aa2690e766313a5bdae1c8a3cc35f5ca60fe44d"
                and node_span.start_offset <= 46567 < node_span.end_offset
                and analysis.text[46567:46572] == "5.3.7"):
            candidates.append(_ReferenceCandidate(
                raw_text="5.3.7", target_kind=NodeKind.CLAUSE, target_label="5.3.7",
                start=46567, end=46572, etsi_designation=("etsi-en-302571", None),
            ))

        cue_pattern = ISO_CLAUSE_CITATION_RE if is_iso else CUE_REFERENCE_RE
        token_pattern = ISO_CLAUSE_TOKEN_RE if is_iso else CLAUSE_LABEL_RE
        if analysis.document.document_id == "anep-87-a-v2":
            cue_pattern = JANUS_CLAUSE_CITATION_RE
            token_pattern = JANUS_CLAUSE_TOKEN_RE
        for match in cue_pattern.finditer(text):
            series = match.group("series")
            series_start = node_span.start_offset + match.start("series")
            series_reason = None
            if is_iso:
                # A qualifier following an ISO citation list applies to the whole list.
                series_reason = _unsafe_reference_reason(
                    analysis, series_start, series_start + len(series), NodeKind.CLAUSE, series,
                )
            for label_match in token_pattern.finditer(series):
                absolute_start = series_start + label_match.start()
                absolute_end = series_start + label_match.end()
                label_span = (absolute_start - node_span.start_offset, absolute_end - node_span.start_offset)
                if (explicit_index := explicit_clauses.get(label_span)) is not None:
                    explicit = candidates[explicit_index]
                    if series_reason and explicit.unsafe_reason is None:
                        candidates[explicit_index] = replace(explicit, unsafe_reason=series_reason)
                    continue
                label = normalize_node_label(label_match.group())
                candidates.append(
                    _ReferenceCandidate(
                        raw_text=label_match.group(),
                        target_kind=NodeKind.CLAUSE,
                        target_label=label,
                        start=absolute_start,
                        end=absolute_end,
                        unsafe_reason=series_reason or _unsafe_reference_reason(
                            analysis, absolute_start, absolute_end, NodeKind.CLAUSE, label,
                        ),
                    )
                )

    if analysis.document.document_id == "anep-87-a-v2":
        for index, item in enumerate(candidates):
            if item.target_kind != NodeKind.CLAUSE or item.target_label not in JANUS_PARAGRAPHS:
                continue
            label, first, last = JANUS_PARAGRAPHS[item.target_label]
            # A clipped clause may contain only a different paragraph.
            if any(
                span.pdf_page_start <= first and last <= span.pdf_page_end
                for target in analysis.nodes if target.kind == NodeKind.CLAUSE and target.label == label
                for span in target.source_spans
            ):
                candidates[index] = replace(item, target_label=label)
            else:
                candidates[index] = replace(item, unsafe_reason="cited paragraph is missing or incomplete")
    by_span = {}
    for candidate in sorted(candidates, key=lambda item: (item.start, item.end)):
        key = (candidate.start, candidate.end, candidate.target_label if candidate.range_implied else None)
        by_span.setdefault(key, candidate)
    return tuple(by_span.values())


def _resolve_reference(
    analysis: StructureAnalysis,
    source_node: StandardNode,
    candidate: _ReferenceCandidate,
    pages: tuple[_PageOffset, ...],
    catalog: Mapping[tuple[str, NodeKind, str], str],
    global_catalog: Mapping[tuple[NodeKind, str], tuple[str, ...]],
    etsi_editions: Mapping[str, Mapping[str, str]],
) -> CrossReference:
    label_key = candidate.target_label.casefold()
    global_candidates = ()
    if not analysis.document.document_id.startswith(("flexray-", "itu-r-", "iso-", "anep-")) and candidate.target_kind not in {
        NodeKind.BIBLIOGRAPHY, NodeKind.EQUATION,
    }:
        global_candidates = global_catalog.get((candidate.target_kind, label_key), ())
    common = {
        "source_node_id": source_node.node_id,
        "raw_text": candidate.raw_text,
        "source_span": _source_span(
            analysis, pages, candidate.start, candidate.end
        ),
        "target_kind": candidate.target_kind,
        "target_label": candidate.target_label,
        "range_implied": candidate.range_implied,
    }
    if candidate.qualified_document:
        target = catalog.get((candidate.qualified_document, candidate.target_kind, label_key))
        if candidate.undated:
            return CrossReference(
                **common, status=ReferenceStatus.UNRESOLVED, candidate_target_ids=(target,) if target else (),
                reason="undated IEEE citation requires confirmation of the applicable edition",
            )
        if target:
            return CrossReference(**common, status=ReferenceStatus.RESOLVED, target_node_id=target)
        return CrossReference(
            **common, status=ReferenceStatus.UNRESOLVED,
            reason=f"no canonical target in cited edition {candidate.qualified_document}",
        )
    if candidate.etsi_designation is not None:
        designation, version = candidate.etsi_designation
        editions = etsi_editions.get(designation, {})
        document_ids = tuple(
            document_id for edition, document_id in editions.items()
            if version is None or edition == version
        )
        targets = tuple(sorted(
            catalog[(document_id, candidate.target_kind, label_key)]
            for document_id in document_ids
            if (document_id, candidate.target_kind, label_key) in catalog
        ))
        if len(document_ids) > 1:
            return CrossReference(
                **common,
                status=ReferenceStatus.AMBIGUOUS if len(targets) > 1 else ReferenceStatus.UNRESOLVED,
                candidate_target_ids=targets,
                reason="multiple indexed editions of the cited ETSI document",
            )
        if targets and designation == "etsi-ts-103836-4-1" and version is None:
            return CrossReference(
                **common, status=ReferenceStatus.UNRESOLVED, candidate_target_ids=targets,
                reason="undated GeoNetworking citation requires confirmation of the latest applicable release",
            )
        if targets:
            return CrossReference(
                **common, status=ReferenceStatus.RESOLVED, target_node_id=targets[0],
            )
        return CrossReference(
            **common, status=ReferenceStatus.UNRESOLVED,
            reason=f"cited ETSI edition or canonical target for {designation} is absent from the corpus",
        )
    # PCTS panels a–c share their parent figure's single caption.
    if (analysis.document.document_id == FLEXRAY_DOCUMENT_IDS["PCTS10"]
            and candidate.target_kind == NodeKind.FIGURE and re.fullmatch(r"(17|19)[abc]", label_key)
            and candidate.flexray_citation is None and candidate.unsafe_reason is None):
        parent = catalog.get((analysis.document.document_id, NodeKind.FIGURE, label_key[:-1]))
        if parent and (analysis.document.document_id, NodeKind.FIGURE, label_key) not in catalog:
            common["target_label"] = label_key[:-1]
            return CrossReference(**common, status=ReferenceStatus.RESOLVED, target_node_id=parent)
    if candidate.flexray_citation is not None:
        document_id = FLEXRAY_DOCUMENT_IDS[candidate.flexray_citation]
        target = catalog.get((document_id, candidate.target_kind, label_key)) if document_id else None
        if target is not None:
            return CrossReference(**common, status=ReferenceStatus.RESOLVED, target_node_id=target)
        return CrossReference(
            **common, status=ReferenceStatus.UNRESOLVED,
            reason=f"cited FlexRay document or canonical target for [{candidate.flexray_citation}] is absent from the corpus",
        )
    if candidate.unsafe_reason is not None:
        return CrossReference(
            **common,
            status=ReferenceStatus.UNRESOLVED,
            candidate_target_ids=global_candidates,
            reason=candidate.unsafe_reason,
        )

    local = catalog.get(
        (analysis.document.document_id, candidate.target_kind, label_key)
    )
    if local is not None:
        return CrossReference(
            **common,
            status=ReferenceStatus.RESOLVED,
            target_node_id=local,
        )

    amended_targets = tuple(
        target
        for document_id in analysis.document.amends
        if (
            target := catalog.get(
                (document_id, candidate.target_kind, label_key)
            )
        )
        is not None
    )
    if len(amended_targets) == 1:
        return CrossReference(
            **common,
            status=ReferenceStatus.RESOLVED,
            target_node_id=amended_targets[0],
        )
    if len(amended_targets) > 1:
        return CrossReference(
            **common,
            status=ReferenceStatus.AMBIGUOUS,
            candidate_target_ids=amended_targets,
            reason="target occurs in multiple documents declared by amends",
        )
    # Other IEEE editions are search leads only. Adding another edition
    # cannot make an absent local clause into two eligible targets.
    if len(global_candidates) > 1 and not analysis.document.document_id.startswith("ieee"):
        return CrossReference(
            **common,
            status=ReferenceStatus.AMBIGUOUS,
            candidate_target_ids=global_candidates,
            reason="target occurs in multiple documents outside the resolution scope",
        )
    return CrossReference(
        **common,
        status=ReferenceStatus.UNRESOLVED,
        candidate_target_ids=global_candidates,
        reason=(
            "target exists outside the source or declared amended documents"
            if global_candidates
            else "no canonical target with this kind and label"
        ),
    )


def _automotive_reference(analysis, node, candidate, qualifiers):
    document = analysis.document.document_id
    target = qualifiers.get(candidate.start)
    if target:
        # The PDF strikes the old number and underlines its replacement.
        # Keep the entire printed span so the editorial change remains visible.
        label = candidate.target_label
        if document == "ieee8021as-2020-cor1-2021" and label == "6.3.3.26.4.3.2":
            label = "6.4.3.2"
        if document == "ieee80211be-2024" and label == "26.5.226.5.6":
            label = "26.5.6"
        return replace(candidate, qualified_document=target, target_label=label,
                       undated=candidate.start in editions.IEEE_UNDATED.get(document, {}))
    if document == "ieee80211-2024":
        # The second citation repeats the BPSK label in the QPSK context.
        if (candidate.target_label == "20.5.3.2.4.2" and node.label == "20.6.2.3.4"
                and analysis.text[max(0, candidate.start - 32):candidate.start].endswith("QPSK described in ")):
            return replace(candidate, unsafe_reason=(
                "printed QPSK reference repeats the BPSK clause. Check 20.5.3.2.4.3 on PDF page 3529"
            ))
        return _ieee_reference(analysis, node, candidate)
    # Restrict suffix recovery to the amendment's actual insertion series.
    end = candidate.end
    if ((document == "ieee80211be-2024" and candidate.target_kind == NodeKind.FIGURE
         and candidate.target_label in {"9-1074a", "9-1074b"}
         and re.match(r"[a-z]\b", analysis.text[end:end+2]))
        or (document == "ieee8021cbdb-2021" and candidate.target_kind == NodeKind.CLAUSE
            and analysis.text[end:end+8] == "a after ")):
        suffix = analysis.text[end]
        return replace(candidate, end=end + 1, raw_text=candidate.raw_text + suffix,
                       target_label=candidate.target_label + suffix)
    return candidate


def _ieee_reference(analysis, node, candidate):
    # Poppler joins the next word to these table numbers. Do not strip
    # genuine amendment suffixes such as the f in the printed Table 9-28f.
    if candidate.target_kind == NodeKind.TABLE and candidate.target_label[-1].isalpha() and re.match(
        r"Table \d+-\d+(?:lists|for|with)\b", analysis.text[candidate.start:candidate.end + 6]
    ):
        return replace(candidate, end=candidate.end - 1, raw_text=candidate.raw_text[:-1],
                       target_label=candidate.target_label[:-1])
    return candidate


def analyze_semantics(
    analyses: Mapping[str, StructureAnalysis],
    *, target_only: Iterable[StructureAnalysis] = (), automotive_ieee: bool = False,
) -> tuple[dict[str, StructureAnalysis], dict[str, tuple[CrossReference, ...]]]:
    """Add definitions, resolve conservative references, and emit lint findings."""

    augmented = {}
    etsi_editions: dict[str, dict[str, str]] = defaultdict(dict)
    for document_id, analysis in analyses.items():
        augmented[document_id], _ = _definition_nodes(analysis)
        if document_id.startswith("etsi-"):
            designation, revision = document_id.rsplit("-v", 1)
            etsi_editions[designation][revision] = document_id

    catalog = {}
    global_targets: dict[tuple[NodeKind, str], list[str]] = defaultdict(list)
    for analysis in augmented.values():
        for node in analysis.nodes:
            key = (node.document_id, node.kind, node.label.casefold())
            if key in catalog:
                raise ValueError(f"duplicate canonical node after semantics: {node.node_id}")
            catalog[key] = node.node_id
            if node.kind != NodeKind.DEFINITION and not node.document_id.startswith(("flexray-", "itu-r-", "iso-", "anep-")):
                global_targets[(node.kind, node.label.casefold())].append(node.node_id)
    # Outline-only documents can supply explicitly cited objects without
    # inferring outgoing references from their page text.
    for analysis in target_only:
        document_id = analysis.document.document_id
        if document_id.startswith("etsi-"):
            designation, revision = document_id.rsplit("-v", 1)
            etsi_editions[designation][revision] = document_id
        for node in analysis.nodes:
            catalog[document_id, node.kind, node.label.casefold()] = node.node_id
    global_catalog = {
        key: tuple(sorted(node_ids)) for key, node_ids in global_targets.items()
    }

    references_by_document = {}
    for document_id, analysis in augmented.items():
        pages = _page_offsets(analysis)
        references = []
        qualifiers = {}
        if automotive_ieee and document_id in editions.IEEE_CITATIONS:
            digest, groups = editions.IEEE_CITATIONS[document_id]
            if _sha256(analysis.text) == digest:
                qualifiers = {start: target for target, offsets in groups.items() for start in offsets}
                qualifiers.update(editions.IEEE_UNDATED.get(document_id, {}))
        diagnostics = list(analysis.diagnostics)
        bibliography = {
            node.label: _etsi_identity(match)
            for node in analysis.nodes
            if node.kind == NodeKind.BIBLIOGRAPHY
            and (match := ETSI_DESIGNATION_RE.match(node.title)) is not None
        }
        for node in analysis.nodes:
            if node.kind in {NodeKind.DEFINITION, NodeKind.BIBLIOGRAPHY, NodeKind.EQUATION}:
                continue
            for candidate in _reference_candidates(analysis, node, bibliography):
                if automotive_ieee:
                    candidate = _automotive_reference(analysis, node, candidate, qualifiers)
                    if (candidate.start == node.source_spans[0].start_offset and node.kind == candidate.target_kind
                            and node.label == candidate.target_label):
                        continue
                reference = _resolve_reference(
                    analysis,
                    node,
                    candidate,
                    pages,
                    catalog,
                    global_catalog,
                    etsi_editions,
                )
                if reference.status != ReferenceStatus.RESOLVED:
                    diagnostics.append(
                        StructureDiagnostic(
                            code=f"{reference.status.value}-reference",
                            severity=(
                                DiagnosticSeverity.ERROR
                                if reference.status == ReferenceStatus.AMBIGUOUS
                                else DiagnosticSeverity.WARNING
                            ),
                            message=(
                                f"{reference.raw_text!r} from {reference.source_node_id} "
                                f"was not resolved: {reference.reason}"
                            ),
                            document_id=document_id,
                            node_id=reference.source_node_id,
                            span=reference.source_span,
                        )
                    )
                references.append(reference)
        references.sort(
            key=lambda reference: (
                reference.source_span.start_offset,
                reference.source_span.end_offset,
            )
        )
        nodes = analysis.nodes
        if document_id.startswith(("itu-r-", "anep-")):
            # Include direct tables and figures in clause lookup. References
            # were derived from the disjoint spans above, so each citation
            # keeps its original owner and source locator.
            object_spans: dict[str, list[SourceSpan]] = defaultdict(list)
            for node in nodes:
                if node.parent_id and node.kind in (NodeKind.TABLE, NodeKind.FIGURE):
                    object_spans[node.parent_id].extend(node.source_spans)
            nodes = tuple(
                replace(node, source_spans=tuple(sorted(
                    (*node.source_spans, *object_spans[node.node_id]),
                    key=lambda span: span.start_offset,
                )))
                if node.node_id in object_spans else node
                for node in nodes
            )
        augmented[document_id] = replace(
            analysis,
            nodes=nodes,
            diagnostics=tuple(diagnostics),
        )
        references_by_document[document_id] = tuple(references)
    return augmented, references_by_document
