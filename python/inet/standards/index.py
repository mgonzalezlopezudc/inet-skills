"""SQLite persistence and query operations for the canonical standards corpus."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

try:
    from . import corpus, editions
    from .model import CrossReference, NodeKind, StandardNode, parse_node_id, reference_display_text
except ImportError:
    import corpus
    import editions
    from model import CrossReference, NodeKind, StandardNode, parse_node_id, reference_display_text


INDEX_SCHEMA_VERSION = 2
SOURCE_SPAN_RE = re.compile(
    r"^(?P<document>[a-z0-9]+(?:[.-][a-z0-9]+)*)@(?P<start>\d+):(?P<end>\d+)$"
)
SEVERITY_ORDER = {"info": 0, "warning": 1, "error": 2}


class StandardsIndexError(RuntimeError):
    """Raised when a structural index cannot satisfy a query."""


class UnknownNode(StandardsIndexError):
    """No canonical node matched the requested identifier."""


def ensure_fts5_available() -> None:
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE fts_probe USING fts5(body)")
    except sqlite3.OperationalError as error:
        raise StandardsIndexError("SQLite was built without FTS5 support") from error
    finally:
        connection.close()


def _node_text(canonical_text: str, node: StandardNode) -> str:
    return "\n\n".join(
        canonical_text[span.start_offset : span.end_offset]
        for span in node.source_spans
    )


def build_index(
    layout: corpus.CorpusLayout, manifest, analyses, references_by_document
) -> Path:
    """Build the relational and full-text index inside a staged corpus."""

    ensure_fts5_available()
    layout.index.parent.mkdir(parents=True, exist_ok=True)
    if layout.index.exists():
        layout.index.unlink()
    connection = sqlite3.connect(layout.index)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE documents (
                document_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                revision TEXT NOT NULL,
                kind TEXT NOT NULL,
                source_path TEXT NOT NULL,
                source_sha256 TEXT NOT NULL,
                pdf_page_count INTEGER NOT NULL,
                amends_json TEXT NOT NULL,
                extracted_pdf_pages_json TEXT
            );
            CREATE TABLE nodes (
                rowid INTEGER PRIMARY KEY,
                node_id TEXT NOT NULL UNIQUE,
                document_id TEXT NOT NULL REFERENCES documents(document_id),
                kind TEXT NOT NULL,
                label TEXT NOT NULL,
                title TEXT NOT NULL,
                parent_id TEXT REFERENCES nodes(node_id),
                source_sha256 TEXT NOT NULL,
                confidence REAL NOT NULL,
                UNIQUE(document_id, kind, label)
            );
            CREATE TABLE node_spans (
                node_id TEXT NOT NULL REFERENCES nodes(node_id),
                ordinal INTEGER NOT NULL,
                pdf_page_start INTEGER NOT NULL,
                pdf_page_end INTEGER NOT NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                text_sha256 TEXT NOT NULL,
                printed_page_start TEXT,
                printed_page_end TEXT,
                PRIMARY KEY(node_id, ordinal)
            );
            CREATE TABLE hierarchy_edges (
                parent_id TEXT NOT NULL REFERENCES nodes(node_id),
                child_id TEXT NOT NULL UNIQUE REFERENCES nodes(node_id),
                ordinal INTEGER NOT NULL,
                PRIMARY KEY(parent_id, child_id)
            );
            CREATE TABLE occurrences (
                occurrence_id INTEGER PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(document_id),
                kind TEXT NOT NULL,
                label TEXT NOT NULL,
                title TEXT NOT NULL,
                raw_heading TEXT NOT NULL,
                pdf_page_start INTEGER NOT NULL,
                pdf_page_end INTEGER NOT NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                text_sha256 TEXT NOT NULL,
                confidence REAL NOT NULL,
                classification TEXT NOT NULL,
                node_id TEXT REFERENCES nodes(node_id),
                reason TEXT
            );
            CREATE TABLE diagnostics (
                diagnostic_id INTEGER PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(document_id),
                code TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                node_id TEXT,
                pdf_page_start INTEGER,
                pdf_page_end INTEGER,
                start_offset INTEGER,
                end_offset INTEGER
            );
            CREATE TABLE cross_references (
                reference_id TEXT PRIMARY KEY,
                source_document_id TEXT NOT NULL REFERENCES documents(document_id),
                source_node_id TEXT NOT NULL REFERENCES nodes(node_id),
                raw_text TEXT NOT NULL,
                pdf_page_start INTEGER NOT NULL,
                pdf_page_end INTEGER NOT NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                text_sha256 TEXT NOT NULL,
                target_kind TEXT NOT NULL,
                target_label TEXT NOT NULL,
                status TEXT NOT NULL,
                target_node_id TEXT REFERENCES nodes(node_id),
                candidate_target_ids_json TEXT NOT NULL,
                reason TEXT
            );
            CREATE INDEX nodes_lookup ON nodes(kind, label, document_id);
            CREATE INDEX nodes_parent ON nodes(parent_id);
            CREATE INDEX occurrences_lookup ON occurrences(document_id, kind, label);
            CREATE INDEX diagnostics_lookup ON diagnostics(severity, code, document_id);
            CREATE INDEX references_source ON cross_references(source_node_id, start_offset);
            CREATE INDEX references_target ON cross_references(target_node_id, start_offset);
            CREATE VIRTUAL TABLE node_fts USING fts5(
                kind,
                label,
                title,
                body,
                content=''
            );
            """
        )
        connection.executemany(
            "INSERT INTO metadata(key, value) VALUES (?, ?)",
            (
                ("index_schema_version", str(INDEX_SCHEMA_VERSION)),
                ("corpus_format", corpus.CORPUS_FORMAT),
                ("corpus_format_version", str(corpus.CORPUS_FORMAT_VERSION)),
            ),
        )

        for document in manifest.documents:
            connection.execute(
                """
                INSERT INTO documents(
                    document_id, title, revision, kind, source_path, source_sha256,
                    pdf_page_count, amends_json, extracted_pdf_pages_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document.document_id,
                    document.title,
                    document.revision,
                    document.kind.value,
                    document.source_path,
                    document.source_sha256,
                    document.pdf_page_count,
                    json.dumps(document.amends),
                    (
                        json.dumps(document.extracted_pdf_pages)
                        if document.extracted_pdf_pages is not None
                        else None
                    ),
                ),
            )

        # Parent foreign keys can point forward, so insert nodes without parent links first.
        for document in manifest.documents:
            analysis = analyses[document.document_id]
            canonical_text = analysis.text
            for node in analysis.nodes:
                cursor = connection.execute(
                    """
                    INSERT INTO nodes(
                        node_id, document_id, kind, label, title, parent_id,
                        source_sha256, confidence
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node.node_id,
                        node.document_id,
                        node.kind.value,
                        node.label,
                        node.title,
                        None,
                        node.source_sha256,
                        node.confidence,
                    ),
                )
                connection.execute(
                    "INSERT INTO node_fts(rowid, kind, label, title, body) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        cursor.lastrowid,
                        node.kind.value,
                        node.label,
                        node.title,
                        _node_text(canonical_text, node),
                    ),
                )
                for ordinal, span in enumerate(node.source_spans):
                    connection.execute(
                        """
                        INSERT INTO node_spans(
                            node_id, ordinal, pdf_page_start, pdf_page_end,
                            start_offset, end_offset, text_sha256,
                            printed_page_start, printed_page_end
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            node.node_id,
                            ordinal,
                            span.pdf_page_start,
                            span.pdf_page_end,
                            span.start_offset,
                            span.end_offset,
                            span.text_sha256,
                            span.printed_page_start,
                            span.printed_page_end,
                        ),
                    )

        for document in manifest.documents:
            analysis = analyses[document.document_id]
            for node in analysis.nodes:
                if node.parent_id is not None:
                    connection.execute(
                        "UPDATE nodes SET parent_id = ? WHERE node_id = ?",
                        (node.parent_id, node.node_id),
                    )
                for ordinal, child_id in enumerate(node.child_ids):
                    connection.execute(
                        "INSERT INTO hierarchy_edges(parent_id, child_id, ordinal) "
                        "VALUES (?, ?, ?)",
                        (node.node_id, child_id, ordinal),
                    )

            for occurrence in analysis.occurrences:
                candidate = occurrence.candidate
                span = candidate.span
                connection.execute(
                    """
                    INSERT INTO occurrences(
                        document_id, kind, label, title, raw_heading,
                        pdf_page_start, pdf_page_end, start_offset, end_offset,
                        text_sha256, confidence, classification, node_id, reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        span.document_id,
                        candidate.kind.value,
                        candidate.label,
                        candidate.title,
                        candidate.raw_heading,
                        span.pdf_page_start,
                        span.pdf_page_end,
                        span.start_offset,
                        span.end_offset,
                        span.text_sha256,
                        candidate.confidence,
                        occurrence.classification.value,
                        occurrence.node_id,
                        occurrence.reason,
                    ),
                )

            for diagnostic in analysis.diagnostics:
                span = diagnostic.span
                connection.execute(
                    """
                    INSERT INTO diagnostics(
                        document_id, code, severity, message, node_id,
                        pdf_page_start, pdf_page_end, start_offset, end_offset
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        diagnostic.document_id,
                        diagnostic.code,
                        diagnostic.severity.value,
                        diagnostic.message,
                        diagnostic.node_id,
                        span.pdf_page_start if span is not None else None,
                        span.pdf_page_end if span is not None else None,
                        span.start_offset if span is not None else None,
                        span.end_offset if span is not None else None,
                    ),
                )

            for reference in references_by_document[document.document_id]:
                if not isinstance(reference, CrossReference):
                    raise TypeError("reference records must be CrossReference values")
                span = reference.source_span
                connection.execute(
                    """
                    INSERT INTO cross_references(
                        reference_id, source_document_id, source_node_id, raw_text,
                        pdf_page_start, pdf_page_end, start_offset, end_offset,
                        text_sha256, target_kind, target_label, status,
                        target_node_id, candidate_target_ids_json, reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        reference.reference_id,
                        span.document_id,
                        reference.source_node_id,
                        reference.raw_text,
                        span.pdf_page_start,
                        span.pdf_page_end,
                        span.start_offset,
                        span.end_offset,
                        span.text_sha256,
                        reference.target_kind.value,
                        reference.target_label,
                        reference.status.value,
                        reference.target_node_id,
                        json.dumps(reference.candidate_target_ids),
                        reference.reason,
                    ),
                )
        connection.commit()
    finally:
        connection.close()
    return layout.index


def _connect(root: Path) -> tuple[corpus.CorpusLayout, sqlite3.Connection]:
    layout = corpus.CorpusLayout(Path(root))
    manifest = corpus.validate_complete_corpus(layout.root, for_query=True)
    if not layout.index.is_file():
        raise StandardsIndexError(
            f"missing structural index: {layout.index}; {corpus.REBUILD_INSTRUCTION}"
        )
    if manifest.artifact_sha256 is not None:
        # Published indexes are closed snapshots. Read only the verified
        # database file, without applying a separate SQLite journal or WAL.
        connection = sqlite3.connect(layout.index.resolve().as_uri() + "?immutable=1", uri=True)
    else:
        connection = sqlite3.connect(layout.index)
    connection.row_factory = sqlite3.Row
    try:
        metadata = dict(connection.execute("SELECT key, value FROM metadata"))
    except sqlite3.Error as error:
        connection.close()
        raise StandardsIndexError(
            f"invalid standards index schema; {corpus.REBUILD_INSTRUCTION}"
        ) from error
    if (
        metadata.get("index_schema_version") != str(INDEX_SCHEMA_VERSION)
        or metadata.get("corpus_format") != corpus.CORPUS_FORMAT
        or metadata.get("corpus_format_version")
        != str(corpus.CORPUS_FORMAT_VERSION)
    ):
        connection.close()
        raise StandardsIndexError(
            f"unsupported standards index schema; {corpus.REBUILD_INSTRUCTION}"
        )
    return layout, connection


def _span_rows(connection: sqlite3.Connection, node_id: str) -> list[dict]:
    document_id = parse_node_id(node_id)[0]
    rows = connection.execute(
        "SELECT * FROM node_spans WHERE node_id = ? ORDER BY ordinal", (node_id,)
    )
    return [
        {
            "document_id": document_id,
            "pdf_page_start": row["pdf_page_start"],
            "pdf_page_end": row["pdf_page_end"],
            "start_offset": row["start_offset"],
            "end_offset": row["end_offset"],
            "text_sha256": row["text_sha256"],
            "printed_page_start": row["printed_page_start"],
            "printed_page_end": row["printed_page_end"],
            "locator": f"{document_id}@{row['start_offset']}:{row['end_offset']}",
        }
        for row in rows
    ]


def _node_summary(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    spans = _span_rows(connection, row["node_id"])
    return {
        "node_id": row["node_id"],
        "document_id": row["document_id"],
        "kind": row["kind"],
        "label": row["label"],
        "title": row["title"],
        "parent_id": row["parent_id"],
        "confidence": row["confidence"],
        "source_spans": spans,
        "page_start": spans[0]["pdf_page_start"],
        "page_end": spans[-1]["pdf_page_end"],
    }


def _read_spans(layout, summary: dict, context_characters: int = 0, *, canonical_text=None) -> tuple[str, list[dict]]:
    if canonical_text is None:
        canonical_text = layout.text(summary["document_id"]).read_text(encoding="utf-8")
    parts = []
    context = []
    for span in summary["source_spans"]:
        start = span["start_offset"]
        end = span["end_offset"]
        part = canonical_text[start:end]
        if hashlib.sha256(part.encode("utf-8")).hexdigest() != span["text_sha256"]:
            raise StandardsIndexError(
                f"source span hash mismatch for {span['locator']}; {corpus.REBUILD_INSTRUCTION}"
            )
        parts.append(part)
        if context_characters:
            context.append(
                {
                    "locator": span["locator"],
                    "before": canonical_text[max(0, start - context_characters) : start],
                    "after": canonical_text[end : end + context_characters],
                }
            )
    return "\n\n".join(parts), context


def _select_node_row(
    connection: sqlite3.Connection,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
) -> sqlite3.Row:
    if node_id is not None:
        parse_node_id(node_id)
        rows = connection.execute(
            "SELECT * FROM nodes WHERE node_id = ?", (node_id,)
        ).fetchall()
    else:
        if kind is None or label is None:
            raise ValueError("kind and label are required for structural lookup")
        try:
            node_kind = NodeKind(kind)
        except ValueError as error:
            raise ValueError(f"unsupported node kind: {kind}") from error
        parameters = [node_kind.value, label]
        sql = "SELECT * FROM nodes WHERE kind = ? AND label = ?"
        if document_id is not None:
            sql += " AND document_id = ?"
            parameters.append(document_id)
        rows = connection.execute(sql, parameters).fetchall()

    if not rows:
        target = node_id or f"{kind} {label}"
        suffix = f" in {document_id}" if document_id else ""
        raise UnknownNode(f"unknown standards node: {target}{suffix}")
    if len(rows) > 1:
        documents = ", ".join(sorted(row["document_id"] for row in rows))
        raise StandardsIndexError(
            f"standards node is ambiguous across {documents}; specify --document"
        )
    return rows[0]


def reviewed_headings(connection, document_id):
    """Number distinct printed headings, keeping continuations with their start."""
    if document_id not in editions.HEADING_REVIEWS:
        return []
    document = connection.execute(
        "SELECT source_sha256 FROM documents WHERE document_id = ? AND extracted_pdf_pages_json IS NULL",
        (document_id,),
    ).fetchone()
    if document is None:
        return []
    candidates = connection.execute(
        """SELECT kind, label, title, pdf_page_start, pdf_page_end, start_offset, end_offset, text_sha256
           FROM occurrences WHERE document_id = ? AND classification = 'ambiguous'
           ORDER BY start_offset""", (document_id,)
    ).fetchall()
    rows = editions.heading_review(document_id, document["source_sha256"], candidates)
    counts = {}
    for row in rows:
        key = row["kind"], row["label"]
        if row["disposition"] == "heading":
            counts[key] = counts.get(key, 0) + 1
        if row["disposition"] in ("heading", "continuation"):
            row["occurrence"] = counts[key]
        row["locator"] = f"{document_id}@{row['start_offset']}:{row['end_offset']}"
    return rows


def _reviewed_definitions(connection, document_id, term):
    review = editions.DEFINITION_REVIEWS.get((document_id, " ".join(term.split()).casefold()))
    if not review:
        return []
    digest, label, entries = review
    if not connection.execute(
        "SELECT 1 FROM documents WHERE document_id = ? AND source_sha256 = ? AND extracted_pdf_pages_json IS NULL",
        (document_id, digest),
    ).fetchone():
        return []
    return [
        dict(label=label, title=f"{label} (clause {clause})", disposition="definition", occurrence=n,
             pdf_page_start=page, pdf_page_end=page, start_offset=start, end_offset=end,
             text_sha256=sha, locator=f"{document_id}@{start}:{end}")
        for n, (clause, page, start, end, sha) in enumerate(entries, 1)
    ]


def _get_reviewed(layout, rows, document_id, kind, label, occurrence, context_characters=0, *, canonical_text=None):
    starts = [row for row in rows if row["disposition"] in ("heading", "definition")]
    if occurrence is None and len(starts) == 1:
        occurrence = 1
    if occurrence is None or not 1 <= occurrence <= len(starts):
        choices = ", ".join(
            f"--occurrence {row['occurrence']} (p{row['pdf_page_start']} at {row['start_offset']}, {row['title']})"
            for row in starts
        )
        raise StandardsIndexError(f"{document_id} {kind} {label}: choose {choices}")
    selected = [row for row in rows if row.get("occurrence") == occurrence]
    spans = [
        {key: row[key] for key in ("locator", "pdf_page_start", "pdf_page_end",
                                   "start_offset", "end_offset", "text_sha256", "disposition")}
        for row in selected
    ]
    result = {
        "type": "reviewed-" + selected[0]["disposition"], "document_id": document_id,
        "kind": kind, "label": selected[0]["label"],
        "title": selected[0]["title"], "occurrence": occurrence, "occurrence_count": len(starts),
        "page_start": spans[0]["pdf_page_start"], "page_end": spans[-1]["pdf_page_end"],
        "source_spans": spans,
    }
    result["text"], context = _read_spans(layout, result, context_characters, canonical_text=canonical_text)
    if context:
        result["context"] = context
    return result


def get_node(
    root: Path,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    occurrence: int | None = None,
    include_children: bool = False,
    include_ancestors: bool = False,
    context_characters: int = 0,
) -> dict:
    if context_characters < 0:
        raise ValueError("context_characters must be non-negative")
    if occurrence is not None and (not document_id or node_id is not None or not kind or not label):
        raise ValueError("--occurrence requires a kind, label and --document")
    layout, connection = _connect(root)
    try:
        if document_id and kind == "clause" and label and node_id is None:
            # Qualified labels index both complete clauses, including same-page
            # repetitions. Never silently choose the first printed occurrence.
            choices = connection.execute(
                """SELECT n.label, n.title, parent.title AS parent_title
                   FROM nodes n LEFT JOIN nodes parent ON parent.node_id = n.parent_id
                   WHERE n.document_id = ? AND n.kind = 'clause'
                   AND n.label IN (?, ?) ORDER BY n.label""",
                (document_id, label + "#1", label + "#2"),
            ).fetchall()
            if len(choices) == 2:
                if occurrence not in (1, 2):
                    options = ", ".join(
                        f"--occurrence {i} ({row['parent_title']} / {row['title']})"
                        for i, row in enumerate(choices, 1)
                    )
                    raise StandardsIndexError(f"{document_id} clause {label}: choose {options}")
                label = choices[occurrence - 1]["label"]
                occurrence = None
        try:
            row = _select_node_row(
                connection, kind=kind, label=label, document_id=document_id, node_id=node_id
            )
        except UnknownNode:
            if node_id is not None or not document_id:
                raise
            if kind == "definition":
                rows = _reviewed_definitions(connection, document_id, label)
            else:
                rows = [r for r in reviewed_headings(connection, document_id)
                        if r["kind"] == kind and r["label"] == label]
            if not rows:
                raise
            if include_children or include_ancestors:
                raise StandardsIndexError("reviewed entries have no canonical hierarchy")
            return _get_reviewed(layout, rows, document_id, kind, label, occurrence, context_characters)
        if occurrence is not None and not (
            occurrence == 1 and document_id == "ieee80211-2024" and kind == "clause" and label == "B.4.14"
        ):
            raise ValueError("--occurrence applies only to reviewed headings or repeated definitions and clauses")
        summary = _node_summary(connection, row)
        summary["text"], context = _read_spans(
            layout, summary, context_characters=context_characters
        )
        if context:
            summary["context"] = context
        if include_children:
            child_rows = connection.execute(
                """
                SELECT child.* FROM hierarchy_edges edge
                JOIN nodes child ON child.node_id = edge.child_id
                WHERE edge.parent_id = ? ORDER BY edge.ordinal
                """,
                (summary["node_id"],),
            )
            summary["children"] = [
                _node_summary(connection, child) for child in child_rows
            ]
        if include_ancestors:
            ancestors = []
            parent_id = summary["parent_id"]
            while parent_id is not None:
                parent = connection.execute(
                    "SELECT * FROM nodes WHERE node_id = ?", (parent_id,)
                ).fetchone()
                if parent is None:
                    raise StandardsIndexError(
                        f"broken hierarchy link from {summary['node_id']} to {parent_id}"
                    )
                parent_summary = _node_summary(connection, parent)
                ancestors.append(parent_summary)
                parent_id = parent["parent_id"]
            summary["ancestors"] = ancestors
        return summary
    finally:
        connection.close()


def get_source_span(root: Path, locator: str, context_characters: int = 0) -> dict:
    if context_characters < 0:
        raise ValueError("context_characters must be non-negative")
    match = SOURCE_SPAN_RE.fullmatch(locator)
    if match is None:
        raise ValueError("source span must have the form document@start:end")
    start = int(match.group("start"))
    end = int(match.group("end"))
    if end <= start:
        raise ValueError("source span end must be greater than start")
    layout, connection = _connect(root)
    try:
        document_id = match.group("document")
        exists = connection.execute(
            "SELECT 1 FROM documents WHERE document_id = ?", (document_id,)
        ).fetchone()
        if exists is None:
            raise StandardsIndexError(f"unknown standards document: {document_id}")
        canonical_text = layout.text(document_id).read_text(encoding="utf-8")
        if end > len(canonical_text):
            raise StandardsIndexError(
                f"source span exceeds {document_id} text length {len(canonical_text)}"
            )
        result = {
            "type": "source-span",
            "locator": locator,
            "document_id": document_id,
            "start_offset": start,
            "end_offset": end,
            "text": canonical_text[start:end],
        }
        if context_characters:
            result["context"] = {
                "before": canonical_text[max(0, start - context_characters) : start],
                "after": canonical_text[end : end + context_characters],
            }
        return result
    finally:
        connection.close()


def _fts_query(user_query: str) -> tuple[str, list[str]]:
    tokens = re.findall(r"[\w]+", user_query, flags=re.UNICODE)
    if not tokens:
        raise ValueError("search query did not contain searchable terms")
    return " AND ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens), tokens


def _snippet(text: str, tokens: list[str], width: int = 240) -> str:
    flattened = " ".join(text.split())
    if len(flattened) <= width:
        return flattened
    lower = flattened.lower()
    positions = [lower.find(token.lower()) for token in tokens]
    positions = [position for position in positions if position >= 0]
    center = min(positions) if positions else 0
    start = max(0, center - width // 3)
    end = min(len(flattened), start + width)
    prefix = "..." if start else ""
    suffix = "..." if end < len(flattened) else ""
    return prefix + flattened[start:end] + suffix


def search(
    root: Path,
    query: str,
    *,
    limit: int = 10,
    document_id: str | None = None,
    kind: str | None = None,
) -> list[dict]:
    if limit <= 0:
        raise ValueError("limit must be positive")
    match_query, tokens = _fts_query(query)
    exact_match = re.fullmatch(
        r"(?i)(clause|table|figure|definition)\s+(.+)", query.strip()
    )
    exact_kind = exact_match.group(1).lower() if exact_match else kind
    exact_label = exact_match.group(2).strip() if exact_match else query.strip()

    layout, connection = _connect(root)
    try:
        sql = """
            SELECT n.*,
                   CASE
                       WHEN lower(n.kind) = lower(?) AND lower(n.label) = lower(?) THEN 0
                       WHEN lower(n.label) = lower(?) THEN 1
                       WHEN lower(n.title) = lower(?) THEN 2
                       ELSE 3
                   END AS exact_rank,
                   bm25(node_fts, 1.0, 8.0, 5.0, 1.0) AS score
            FROM node_fts
            JOIN nodes n ON n.rowid = node_fts.rowid
            WHERE node_fts MATCH ?
        """
        parameters = [exact_kind or "", exact_label, exact_label, query.strip(), match_query]
        if document_id is not None:
            sql += " AND n.document_id = ?"
            parameters.append(document_id)
        if kind is not None:
            node_kind = NodeKind(kind)
            sql += " AND n.kind = ?"
            parameters.append(node_kind.value)
        sql += " ORDER BY exact_rank, score, n.document_id, n.kind, n.label LIMIT ?"
        parameters.append(limit)
        rows = connection.execute(sql, parameters).fetchall()
        results = []
        for row in rows:
            summary = _node_summary(connection, row)
            text, _ = _read_spans(layout, summary)
            summary["snippet"] = _snippet(text, tokens)
            summary["score"] = row["score"]
            results.append(summary)
        return results
    finally:
        connection.close()


def _citation_review(connection, row, text):
    """Keep reading aids separate from the destination printed by the publisher."""
    doc = row["source_document_id"]
    for offsets, printed, verdict, note, passages in editions.CITATION_REVIEWS.get(doc, ()):
        if row["start_offset"] not in offsets or row["raw_text"] != printed:
            continue
        if not connection.execute(
            "SELECT 1 FROM documents WHERE document_id = ? AND source_sha256 = ? AND extracted_pdf_pages_json IS NULL",
            (doc, editions.REVIEW_PDFS[doc]),
        ).fetchone() or hashlib.sha256(text.encode("utf-8")).hexdigest() != editions.REVIEW_TEXTS[doc]:
            return None
        available = []
        missing = []
        for node_id in passages:
            target_doc, _, _ = parse_node_id(node_id)
            node = connection.execute(
                """SELECT n.* FROM nodes n JOIN documents d USING(document_id)
                   WHERE n.node_id = ? AND d.source_sha256 = ? AND d.extracted_pdf_pages_json IS NULL""",
                (node_id, editions.REVIEW_PDFS[target_doc]),
            ).fetchone()
            if node is None:
                missing.append(node_id)
            else:
                available.append(_node_summary(connection, node))
        return {"verdict": verdict, "note": note, "passages": available, "unavailable": missing}
    return None


def _reference_summary(
    layout: corpus.CorpusLayout,
    connection: sqlite3.Connection,
    row: sqlite3.Row,
    *, canonical_text=None,
) -> dict:
    locator = (
        f"{row['source_document_id']}@{row['start_offset']}:{row['end_offset']}"
    )
    if canonical_text is None:
        canonical_text = layout.text(row["source_document_id"]).read_text(encoding="utf-8")
    source_text = canonical_text[row["start_offset"] : row["end_offset"]]
    if hashlib.sha256(source_text.encode("utf-8")).hexdigest() != row["text_sha256"]:
        raise StandardsIndexError(
            f"source span hash mismatch for {locator}; {corpus.REBUILD_INSTRUCTION}"
        )
    if reference_display_text(row["source_document_id"], source_text) != row["raw_text"]:
        raise StandardsIndexError(
            f"reference text mismatch for {locator}; {corpus.REBUILD_INSTRUCTION}"
        )
    source_row = connection.execute(
        "SELECT * FROM nodes WHERE node_id = ?", (row["source_node_id"],)
    ).fetchone()
    if source_row is None:
        raise StandardsIndexError(
            f"broken reference source link to {row['source_node_id']}"
        )
    target = None
    if row["target_node_id"] is not None:
        target_row = connection.execute(
            "SELECT * FROM nodes WHERE node_id = ?", (row["target_node_id"],)
        ).fetchone()
        if target_row is None:
            raise StandardsIndexError(
                f"broken reference target link to {row['target_node_id']}"
            )
        target = _node_summary(connection, target_row)
    review = _citation_review(connection, row, canonical_text) if row["status"] == "unresolved" else None
    return {
        "reference_id": row["reference_id"],
        **({"citation_review": review} if review else {}),
        "source_node_id": row["source_node_id"],
        "source": _node_summary(connection, source_row),
        "raw_text": row["raw_text"],
        "source_span": {
            "document_id": row["source_document_id"],
            "pdf_page_start": row["pdf_page_start"],
            "pdf_page_end": row["pdf_page_end"],
            "start_offset": row["start_offset"],
            "end_offset": row["end_offset"],
            "text_sha256": row["text_sha256"],
            "locator": locator,
        },
        "target_kind": row["target_kind"],
        "target_label": row["target_label"],
        "status": row["status"],
        "target_node_id": row["target_node_id"],
        "target": target,
        "candidate_target_ids": json.loads(row["candidate_target_ids_json"]),
        "reason": row["reason"],
        **({"range_implied": True} if ":range:" in row["reference_id"] else {}),
    }


# Reviewed external qualifiers, grouped by the source and destination index.
# The same label can refer to unrelated objects in other standards. Require
# the exact source node and offset as well as both complete edition hashes.
_ARCHIVE_LINKS = {
    ("etsi", "ieee"): (
        (27907, "etsi-en-303797-v2.1.1:clause:4.2", "ieee80211-2020:clause:E.2.4"),
        (36393, "etsi-en-303797-v2.1.1:clause:4.3.5", "ieee80211bd-2022:table:32-6"),
        (36405, "etsi-en-303797-v2.1.1:clause:4.3.5", "ieee80211bd-2022:table:32-8"),
        (36421, "etsi-en-303797-v2.1.1:clause:4.3.5", "ieee80211bd-2022:table:32-20"),
    ),
    ("ieee", "nist"): (
        (10257135, "ieee80211-2020:clause:12.11.2.3.3", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (10264925, "ieee80211-2020:clause:12.11.2.3.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (10272936, "ieee80211-2020:clause:12.11.2.4.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (13103640, "ieee80211-2024:clause:12.11.2.3.3", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (13111969, "ieee80211-2024:clause:12.11.2.3.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (13120937, "ieee80211-2024:clause:12.11.2.4.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (13167356, "ieee80211-2024:clause:12.13.3.2", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (1879528, "ieee80211be-2024:clause:12.11.2.3.3", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (1888443, "ieee80211be-2024:clause:12.11.2.3.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (1893644, "ieee80211be-2024:clause:12.11.2.4.3", "nist-sp-800-56a-r2:clause:5.6.2.3"),
        (1898104, "ieee80211be-2024:clause:12.11.2.4.5", "nist-sp-800-56a-r2:clause:5.6.2.3"),
    ),
    ("ieee", "opengroup"): (
        (4102987, "ieee80211-2016:figure:9-430", "posix-1003.1-2004-ch08:clause:8.3"),
        (4901238, "ieee80211-2020:figure:9-474", "posix-1003.1-2004-ch08:clause:8.3"),
        (5223473, "ieee80211-2024:figure:9-555", "posix-1003.1-2004-ch08:clause:8.3"),
    ),
    ("ieee", "iso"): (
        (924328, "ieee80211-2016:clause:3.2", "iso-iec-7498-1-1994:clause:5.8.1.9"),
        (1124090, "ieee80211-2020:clause:3.2", "iso-iec-7498-1-1994:clause:5.8.1.9"),
    ),
}
_ARCHIVE_DIGESTS = {
    "etsi-en-303797-v2.1.1": "7bf0c40e722dc74555f3c1067150b9e68a904269c40bfa13dc24076acb0ec0a1",
    **{key: digest for key, _, _, digest in editions.EDITIONS.values()},
    **editions.REVIEW_PDFS,
}


def _archive_references(layout, connection, node_id, incoming):
    result = []
    for (source_index, target_index), links in _ARCHIVE_LINKS.items():
        local, peer = (target_index, source_index) if incoming else (source_index, target_index)
        if layout.root.name != local:
            continue
        matches = [link for link in links if link[2 if incoming else 1] == node_id]
        sibling = layout.root.parent / peer
        if not matches or not (sibling / "corpus.json").is_file():
            continue
        other_layout, other = _connect(sibling)
        try:
            src_layout, src, dst = (other_layout, other, connection) if incoming else (layout, connection, other)
            for offset, source, target in matches:
                document, kind, label = parse_node_id(target)
                row = src.execute(
                    """SELECT r.* FROM cross_references r JOIN documents d ON d.document_id = r.source_document_id
                       WHERE source_node_id = ? AND start_offset = ? AND target_kind = ? AND target_label = ?
                       AND status = 'unresolved' AND d.source_sha256 = ? AND d.extracted_pdf_pages_json IS NULL""",
                    (source, offset, kind.value, label, _ARCHIVE_DIGESTS[parse_node_id(source)[0]]),
                ).fetchone()
                destination = dst.execute(
                    """SELECT n.* FROM nodes n JOIN documents d USING(document_id)
                       WHERE node_id = ? AND d.source_sha256 = ? AND d.extracted_pdf_pages_json IS NULL""",
                    (target, _ARCHIVE_DIGESTS[document]),
                ).fetchone()
                if row and destination:
                    entry = _reference_summary(src_layout, src, row)
                    entry.update(status="resolved", target_node_id=target, target=_node_summary(dst, destination),
                                 reason=None, candidate_target_ids=[], source_index=source_index, target_index=target_index)
                    result.append(entry)
        finally:
            other.close()
    return result


def _heading_links(layout, connection, document, *, rows=None, selector=None):
    """Match reviewed source offsets in either direction without inventing node IDs."""
    groups = editions.HEADING_CITATIONS.get(document, {})
    if selector is None:
        starts = {row["start_offset"] for row in rows if row["status"] == "unresolved"}
        if not any(starts.intersection(offsets) for offsets in groups.values()):
            return None, {}
    headings = reviewed_headings(connection, document)
    if selector is not None:
        kind, label, occurrence = selector
        headings = [h for h in headings if h["kind"] == kind and h["label"] == label]
    if not headings:
        return None, {}
    text = layout.text(document).read_text(encoding="utf-8")
    if groups and hashlib.sha256(text.encode("utf-8")).hexdigest() != editions.IEEE_CITATIONS[document][0]:
        return None, {}

    def target(kind, label, number):
        matches = [h for h in headings if h["kind"] == kind and h["label"] == label]
        return _get_reviewed(layout, matches, document, kind, label, number, canonical_text=text)

    selected = None
    if selector is not None:
        selected = target(kind, label, occurrence)
        rows = connection.execute(
            """SELECT * FROM cross_references WHERE source_document_id = ? AND target_kind = ?
               AND target_label = ? AND status = 'unresolved' ORDER BY start_offset, reference_id""",
            (document, kind, label),
        )
    choices = {(k, l, start): n for (k, l, n), offsets in groups.items() for start in offsets}
    links = {}
    for row in rows:
        kind, label, start = row["target_kind"], row["target_label"], row["start_offset"]
        number = choices.get((kind, label, start))
        if number is None or row["status"] != "unresolved":
            continue
        pdf_number = editions.HEADING_LINK_CONFLICTS.get((document, start))
        if selected and (number != selected["occurrence"] or pdf_number):
            continue
        entry = _reference_summary(layout, connection, row, canonical_text=text)
        heading = selected or target(kind, label, number)
        if pdf_number:
            linked = target(kind, label, pdf_number)
            entry["heading_candidates"] = {"prose": heading, "pdf_link": linked}
            entry["reason"] = (
                f"Prose suggests --occurrence {number} (PDF p. {heading['page_start']}, {heading['title']}). "
                f"PDF link points to --occurrence {pdf_number} (PDF p. {linked['page_start']}, {linked['title']})."
            )
        else:
            entry.update(status="reviewed-heading", target=heading, reason=None, candidate_target_ids=[])
        links[row["reference_id"]] = entry
    return selected, links


def _reference_result(
    root: Path,
    *,
    incoming: bool,
    kind: str | None,
    label: str | None,
    document_id: str | None,
    node_id: str | None,
    limit: int,
    occurrence: int | None = None,
) -> dict:
    if limit <= 0:
        raise ValueError("limit must be positive")
    if occurrence is not None and (not document_id or node_id or not kind or not label):
        raise ValueError("--occurrence requires a kind, label and --document")
    layout, connection = _connect(root)
    try:
        if incoming and document_id and not node_id:
            heading, links = _heading_links(layout, connection, document_id, selector=(kind, label, occurrence))
            if heading:
                return {"node": heading, "direction": "incoming", "total": len(links), "limit": limit,
                        "references": list(links.values())[:limit]}
        if occurrence is not None:
            raise ValueError("--occurrence requires a reviewed repeated reference target")
        node_row = _select_node_row(
            connection,
            kind=kind,
            label=label,
            document_id=document_id,
            node_id=node_id,
        )
        column = "target_node_id" if incoming else "source_node_id"
        total = connection.execute(
            f"SELECT count(*) FROM cross_references WHERE {column} = ?",
            (node_row["node_id"],),
        ).fetchone()[0]
        rows = connection.execute(
            f"SELECT * FROM cross_references WHERE {column} = ? "
            "ORDER BY source_document_id, start_offset, reference_id LIMIT ?",
            (node_row["node_id"], limit),
        ).fetchall()
        links = _archive_references(layout, connection, node_row["node_id"], incoming)
        # Incoming sibling links precede local results. Outgoing links
        # replace existing local rows and retain their original ordering.
        by_id = {entry["reference_id"]: entry for entry in links}
        if not incoming:
            _, reviewed = _heading_links(layout, connection, node_row["document_id"], rows=rows)
            by_id.update(reviewed)
        results = links if incoming else []
        if incoming:
            total += len(links)
        for row in rows:
            if len(results) >= limit:
                break
            results.append(by_id.get(row["reference_id"]) or _reference_summary(layout, connection, row))
        return {
            "node": _node_summary(connection, node_row),
            "direction": "incoming" if incoming else "outgoing",
            "total": total,
            "limit": limit,
            "references": results[:limit],
        }
    finally:
        connection.close()


def references(
    root: Path,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    limit: int = 100,
) -> dict:
    """Return outgoing references, including unresolved and ambiguous records."""

    return _reference_result(
        root,
        incoming=False,
        kind=kind,
        label=label,
        document_id=document_id,
        node_id=node_id,
        limit=limit,
    )


def referenced_by(
    root: Path,
    *,
    kind: str | None = None,
    label: str | None = None,
    document_id: str | None = None,
    node_id: str | None = None,
    limit: int = 100,
    occurrence: int | None = None,
) -> dict:
    """Return incoming edges to a canonical node or a reviewed heading."""

    return _reference_result(
        root,
        incoming=True,
        occurrence=occurrence,
        kind=kind,
        label=label,
        document_id=document_id,
        node_id=node_id,
        limit=limit,
    )


def define(
    root: Path,
    term: str,
    *,
    document_id: str | None = None,
    occurrence: int | None = None,
) -> dict:
    if occurrence is not None and not document_id:
        raise ValueError("--occurrence requires --document")
    normalized = " ".join(term.split())
    if not normalized:
        raise ValueError("definition term must not be empty")
    layout, connection = _connect(root)
    try:
        parameters = [NodeKind.DEFINITION.value, normalized]
        sql = "SELECT * FROM nodes WHERE kind = ? AND lower(label) = lower(?)"
        if document_id is not None:
            sql += " AND document_id = ?"
            parameters.append(document_id)
        rows = connection.execute(sql, parameters).fetchall()
        if not rows:
            reviewed = _reviewed_definitions(connection, document_id, normalized)
            if reviewed:
                return _get_reviewed(layout, reviewed, document_id, "definition", normalized, occurrence)
            suffix = f" in {document_id}" if document_id else ""
            raise StandardsIndexError(f"unknown standards definition: {normalized}{suffix}")
        if occurrence is not None:
            raise ValueError("--occurrence requires a repeated definition")
        if len(rows) > 1:
            documents = ", ".join(sorted(row["document_id"] for row in rows))
            raise StandardsIndexError(
                f"standards definition is ambiguous across {documents}; specify --document"
            )
        summary = _node_summary(connection, rows[0])
        summary["text"], _ = _read_spans(layout, summary)
        return summary
    finally:
        connection.close()


def lint(
    root: Path,
    *,
    document_id: str | None = None,
    minimum_severity: str = "warning",
    limit: int = 100,
) -> dict:
    if minimum_severity not in SEVERITY_ORDER:
        raise ValueError(f"unknown diagnostic severity: {minimum_severity}")
    if limit <= 0:
        raise ValueError("limit must be positive")
    _, connection = _connect(root)
    try:
        where = ""
        parameters: list = []
        if document_id is not None:
            where = " WHERE document_id = ?"
            parameters.append(document_id)
        count_rows = connection.execute(
            "SELECT severity, code, count(*) AS count FROM diagnostics"
            + where
            + " GROUP BY severity, code ORDER BY severity, code",
            parameters,
        )
        counts: dict[str, dict[str, int]] = {}
        for row in count_rows:
            counts.setdefault(row["severity"], {})[row["code"]] = row["count"]

        severities = [
            severity
            for severity, rank in SEVERITY_ORDER.items()
            if rank >= SEVERITY_ORDER[minimum_severity]
        ]
        placeholders = ",".join("?" for _ in severities)
        finding_sql = f"SELECT * FROM diagnostics WHERE severity IN ({placeholders})"
        finding_parameters: list = list(severities)
        if document_id is not None:
            finding_sql += " AND document_id = ?"
            finding_parameters.append(document_id)
        finding_sql += (
            " ORDER BY CASE severity WHEN 'error' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, "
            "document_id, code, diagnostic_id LIMIT ?"
        )
        finding_parameters.append(limit)
        findings = [dict(row) for row in connection.execute(finding_sql, finding_parameters)]
        # Preserve the extraction diagnostics, including severity and counts.
        ambiguous = [f for f in findings if f["code"] == "unresolved-heading-ambiguity"]
        reviews = {
            (doc, row["start_offset"], row["end_offset"]): row
            for doc in {f["document_id"] for f in ambiguous}
            for row in reviewed_headings(connection, doc)
        }
        for finding in ambiguous:
            row = reviews.get((finding["document_id"], finding["start_offset"], finding["end_offset"]))
            if row:
                finding["heading_review"] = {
                    key: row.get(key) for key in ("kind", "label", "locator", "disposition", "occurrence")
                }
        total = sum(sum(code_counts.values()) for code_counts in counts.values())
        return {
            "counts": counts,
            "total": total,
            "minimum_severity": minimum_severity,
            "limit": limit,
            "findings": findings,
        }
    finally:
        connection.close()


def document_counts(root: Path) -> dict[str, dict[str, int]]:
    _, connection = _connect(root)
    try:
        result = {}
        for row in connection.execute(
            """
            SELECT d.document_id,
                   (SELECT count(*) FROM nodes n
                    WHERE n.document_id = d.document_id) AS nodes,
                   (SELECT count(*) FROM occurrences o
                    WHERE o.document_id = d.document_id) AS occurrences,
                   (SELECT count(*) FROM diagnostics x
                    WHERE x.document_id = d.document_id) AS diagnostics,
                   (SELECT count(*) FROM cross_references r
                    WHERE r.source_document_id = d.document_id) AS reference_count
            FROM documents d
            ORDER BY d.document_id
            """
        ):
            result[row["document_id"]] = {
                "nodes": row["nodes"],
                "occurrences": row["occurrences"],
                "diagnostics": row["diagnostics"],
                "references": row["reference_count"],
            }
        return result
    finally:
        connection.close()
