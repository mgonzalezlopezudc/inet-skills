import hashlib
import os
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest import mock

try:
    from . import corpus, index, model, semantics, structure
except ImportError:
    import corpus
    import index
    import model
    import semantics
    import structure


HASH = "a" * 64


class StandardsIndexTest(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.layout = corpus.CorpusLayout(self.root)
        self.base = model.StandardDocument(
            document_id="ieee80211-2024",
            title="IEEE Std 802.11-2024",
            revision="2024",
            kind=model.DocumentKind.BASE_STANDARD,
            source_path="base.pdf",
            source_sha256=HASH,
            pdf_page_count=1,
        )
        self.amendment = model.StandardDocument(
            document_id="ieee80211be-2024",
            title="IEEE Std 802.11be-2024",
            revision="2024",
            kind=model.DocumentKind.AMENDMENT,
            source_path="amendment.pdf",
            source_sha256="b" * 64,
            pdf_page_count=1,
            amends=("ieee80211-2024",),
        )
        base_text = (
            "3. Terms and definitions\n"
            "3.1 Definitions\n\n"
            "association: The service that establishes a mapping.\n\n"
            "10. Medium access control\n"
            "Overview text.\n"
            "10.1 Block Ack overview\n"
            "Block Ack setup behavior and dialog tokens are described in 11.2.\n"
            "11.2 Orphan child\n"
            "Orphan text.\n"
        )
        amendment_text = (
            "3. Terms and definitions\n"
            "3.1 Definitions\n\n"
            "association: The amended service that establishes a mapping.\n\n"
            "10. Amendment material\n"
            "Amendment overview.\n"
            "10.1 Block Ack overview\n"
            "Enhanced Block Ack setup behavior is described in 11.2.\n"
        )
        structural_analyses = {
            self.base.document_id: structure.analyze_structure(
                self.base, [(1, base_text)]
            ),
            self.amendment.document_id: structure.analyze_structure(
                self.amendment, [(1, amendment_text)]
            ),
        }
        self.analyses, self.references = semantics.analyze_semantics(
            structural_analyses
        )
        self.manifest = corpus.CorpusManifest(
            generated_at="2026-09-03T12:00:00+00:00",
            extractor=corpus.ExtractionRecord(
                implementation="test", version="1", arguments=()
            ),
            documents=(self.base, self.amendment),
        )
        for document in self.manifest.documents:
            analysis = self.analyses[document.document_id]
            self.layout.text(document.document_id).parent.mkdir(parents=True)
            self.layout.text(document.document_id).write_text(
                analysis.text, encoding="utf-8"
            )
        corpus.write_manifest(self.root, self.manifest)
        index.build_index(
            self.layout, self.manifest, self.analyses, self.references
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_reviewed_same_page_headings_need_an_explicit_choice(self):
        doc = self.base.document_id
        text = ("1. Overview\nMain text.\n1.1 First heading\nFirst text.\n"
                "1.1 Second heading\nSecond text.\n2. Conclusion\n")
        self.analyses[doc] = structure.analyze_structure(self.base, [(1, text)])
        self.layout.text(doc).write_text(text, encoding="utf-8")
        index.build_index(self.layout, self.manifest, self.analyses, {key: () for key in self.analyses})
        target = dict(document_id=doc, kind="clause", label="1.1")
        with self.assertRaises(index.UnknownNode):
            index.get_node(self.root, **target, occurrence=1)
        digest = "f14c91dadfa580241aa3f3d30b5c927777b52b3f391cbb831425af34c9f12c2b"
        with mock.patch.dict(index.editions.HEADING_REVIEWS, {doc: digest}):
            for number in (None, 0, 3):
                with self.assertRaisesRegex(index.StandardsIndexError, "--occurrence 1.*--occurrence 2"):
                    index.get_node(self.root, **target, occurrence=number)
            item = index.get_node(self.root, **target, occurrence=2, context_characters=8)
            self.assertEqual(item["type"], "reviewed-heading")
            self.assertNotIn("node_id", item)
            self.assertEqual(item["text"], "1.1 Second heading")
            self.assertEqual(item["context"][0]["locator"], f"{doc}@53:71")
            report = index.lint(self.root, document_id=doc, minimum_severity="error")
            self.assertEqual(report["counts"]["error"]["unresolved-heading-ambiguity"], 2)
            self.assertEqual([r["heading_review"]["occurrence"] for r in report["findings"]], [1, 2])
            with self.assertRaisesRegex(index.StandardsIndexError, "hierarchy"):
                index.get_node(self.root, **target, occurrence=2, include_children=True)
            with self.assertRaises(index.UnknownNode):
                index.get_node(self.root, node_id=f"{doc}:clause:1.1")
            with closing(index.sqlite3.connect(self.layout.index)) as db:
                for column, value in (("source_sha256", "d" * 64), ("extracted_pdf_pages_json", "[1]")):
                    db.execute(f"UPDATE documents SET {column} = ? WHERE document_id = ?", (value, doc))
                    db.row_factory = index.sqlite3.Row
                    self.assertEqual(index.reviewed_headings(db, doc), [])
                    db.rollback()
                db.execute("UPDATE occurrences SET start_offset = 0 WHERE label = '1.1'")
                self.assertEqual(index.reviewed_headings(db, doc), [])

    def test_reference_to_reviewed_heading_is_scoped_to_its_source_offset(self):
        doc = self.base.document_id
        text = ("1. Overview\nMain text.\n1.1 First heading\nFirst text.\n"
                "1.1 Second heading\nSecond text.\n2. Conclusion\nSee 1.1. Compare 1.1. Also see 1.1.\n")
        analysis = structure.analyze_structure(self.base, [(1, text)])
        _, refs = semantics.analyze_semantics({doc: analysis})
        self.analyses[doc] = analysis
        self.layout.text(doc).write_text(text, encoding="utf-8")
        refs[self.amendment.document_id] = ()
        index.build_index(self.layout, self.manifest, self.analyses, refs)
        selector = dict(document_id=doc, kind="clause", label="1.1")
        source = f"{doc}:clause:2"
        snapshot = "f14c91dadfa580241aa3f3d30b5c927777b52b3f391cbb831425af34c9f12c2b"
        digest = "e618480881c571282043d1002bd33662283f8ee7445eb28484aa03c6ccd236d1"
        choices = {("clause", "1.1", 2): (103,)}
        with (mock.patch.dict(index.editions.HEADING_REVIEWS, {doc: snapshot}),
              mock.patch.dict(index.editions.IEEE_CITATIONS, {doc: (digest, {})}),
              mock.patch.dict(index.editions.HEADING_CITATIONS, {doc: choices})):
            first, second = index.references(self.root, node_id=source)["references"]
            self.assertEqual(first["status"], "reviewed-heading")
            self.assertIsNone(first["target_node_id"])
            self.assertEqual(first["target"], index.get_node(self.root, **selector, occurrence=2))
            self.assertEqual(second["status"], "unresolved")
            self.assertEqual(index.referenced_by(self.root, **selector, occurrence=1)["total"], 0)
            self.assertEqual(index.referenced_by(self.root, **selector, occurrence=2)["references"], [first])
            for n in (None, 0, 3):
                with self.assertRaisesRegex(index.StandardsIndexError, "choose"):
                    index.referenced_by(self.root, **selector, occurrence=n)
            with mock.patch.dict(index.editions.HEADING_LINK_CONFLICTS, {(doc, 103): 1}):
                conflict = index.references(self.root, node_id=source)["references"][0]
                self.assertEqual(conflict["status"], "unresolved")
                self.assertIsNone(conflict["target"])
                self.assertEqual(conflict["heading_candidates"]["pdf_link"]["occurrence"], 1)
                self.assertEqual(conflict["heading_candidates"]["prose"]["occurrence"], 2)
                for n in (1, 2):
                    self.assertEqual(index.referenced_by(self.root, **selector, occurrence=n)["total"], 0)
            self.layout.text(doc).write_text(text.replace("Main", "More"), encoding="utf-8")
            self.assertEqual(index.references(self.root, node_id=source)["references"][0]["status"], "unresolved")

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS IEEE corpus")
    def test_table_occurrences_preserve_continuations_and_limit(self):
        root = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        selector = dict(kind="table", label="24-1", document_id="ieee80211-2020")
        one = index.referenced_by(root, **selector, occurrence=1)
        self.assertEqual([s["pdf_page_start"] for s in one["node"]["source_spans"]], [3321, 3322])
        self.assertEqual(one["total"], 1)
        three = index.referenced_by(root, **selector, occurrence=3, limit=1)
        self.assertEqual(three["total"], 3)
        self.assertEqual(len(three["references"]), 1)
        self.assertEqual(three["references"][0]["target"]["page_start"], 3344)

    def test_occurrence_never_selects_an_ordinary_node(self):
        with self.assertRaisesRegex(ValueError, "--document"):
            index.get_node(self.root, kind="clause", label="10.1", occurrence=1)
        with self.assertRaisesRegex(ValueError, "only to reviewed headings"):
            index.get_node(self.root, document_id=self.base.document_id,
                           kind="clause", label="10.1", occurrence=1)

    @unittest.skipUnless(os.environ.get("INET_STANDARDS_CORPUS"), "requires generated IEEE corpus")
    def test_reviewed_ieee_heading_locations(self):
        _, connection = index._connect(Path(os.environ["INET_STANDARDS_CORPUS"]))
        with closing(connection):
            rows = {doc: index.reviewed_headings(connection, doc) for doc in (
                "ieee80211-2020", "ieee80211-2024", "ieee80211be-2024", "ieee8021q-2022",
            )}
        self.assertEqual(Counter(r["disposition"] for group in rows.values() for r in group),
                         {"heading": 98, "continuation": 7, "prose": 2, "diagram": 1})
        for doc, label, expected in (
            ("ieee80211be-2024", "36.3.13", [(684, None), (814, 1)]),
            ("ieee80211be-2024", "4", [(66, 1), (519, None)]),
            ("ieee80211be-2024", "AH-1", [(986, 1), (1000, 2)]),
            ("ieee80211-2024", "8.3.5.17.3", [(655, 1), (655, 2)]),
            ("ieee80211-2024", "B.4.14", [(4927, 1), (4928, 1)]),
            ("ieee80211-2020", "E.2", [(4126, 1), (4126, None)]),
            ("ieee80211-2020", "24-1", [(3321, 1), (3322, 1), (3330, 2), (3331, 2), (3344, 3), (3345, 4)]),
            ("ieee8021q-2022", "17-31", [(672, 1), (673, 1), (682, 2)]),
        ):
            with self.subTest(doc=doc, label=label):
                self.assertEqual([(r["pdf_page_start"], r.get("occurrence"))
                                  for r in rows[doc] if r["label"] == label], expected)

    @unittest.skipUnless(os.environ.get("INET_STANDARDS_CORPUS"), "requires generated IEEE corpus")
    def test_inet_wireless_heading_choices(self):
        root = Path(os.environ["INET_STANDARDS_CORPUS"])
        expected = {
            "ieee80211-2012": {
                **{f"6.3.42.2{suffix}": (320, 321) for suffix in ("", ".1", ".2", ".3", ".4")},
                "11.5.9.3": (1326,),
                "18": (1681,),
            },
            "ieee80211ax-2021": {"9-277": (162, 164)},
            "ieee80211e-2005": {"7.2.3.4": (58,), "9.9.2.1": (108,)},
        }
        _, connection = index._connect(root)
        with closing(connection):
            for doc, labels in expected.items():
                rows = index.reviewed_headings(connection, doc)
                kind = "table" if doc == "ieee80211ax-2021" else "clause"
                with self.subTest(document=doc):
                    self.assertCountEqual(
                        [(r["kind"], r["label"], r["occurrence"], r["pdf_page_start"])
                         for r in rows if r.get("occurrence") is not None],
                        [(kind, label, n, page) for label, pages in labels.items()
                         for n, page in enumerate(pages, 1)],
                    )
        unique = index.get_node(root, document_id="ieee80211-2012", kind="clause", label="18")
        self.assertEqual(unique["page_start"], 1681)
        self.assertIn("OFDM", unique["text"])
        with self.assertRaisesRegex(index.StandardsIndexError, "choose"):
            index.get_node(root, document_id="ieee80211ax-2021", kind="table", label="9-277")
        second = index.get_node(root, document_id="ieee80211ax-2021", kind="table",
                                label="9-277", occurrence=2)
        self.assertEqual(second["page_start"], 164)
        self.assertIn("Power Count", second["text"])

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS IEEE corpus")
    def test_repeated_ethernet_clause_locations(self):
        root = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        _, connection = index._connect(root)
        with closing(connection):
            rows = index.reviewed_headings(connection, "ieee8023-2022")
        expected = {
            "30.12.3.1.24": (1184, 1193),
            "30.12.3.1.25": (1185, 1193),
            "30.12.3.1.26": (1185, 1193),
            "30.12.3.1.27": (1185, 1193),
            "30.12.3.1.28": (1186, 1193),
            "30.12.3.1.29": (1186, 1194),
            "30.12.3.1.30": (1186, 1194),
            "30.12.3.1.31": (1186, 1194),
            "45.2.7.11.9": (2111, 2112),
        }
        self.assertCountEqual(
            [(r["kind"], r["label"], r["disposition"], r["occurrence"], r["pdf_page_start"]) for r in rows],
            [("clause", label, "heading", n, page)
             for label, pages in expected.items() for n, page in enumerate(pages, 1)],
        )
        with self.assertRaisesRegex(index.StandardsIndexError, "choose"):
            index.get_node(root, document_id="ieee8023-2022", kind="clause", label="45.2.7.11.9")
        second = index.get_node(root, document_id="ieee8023-2022", kind="clause",
                                label="45.2.7.11.9", occurrence=2)
        self.assertEqual(second["page_start"], 2112)
        self.assertIn("40GBASE-T", second["text"])

    def test_exact_lookup_requires_document_for_cross_document_label(self):
        with self.assertRaisesRegex(index.StandardsIndexError, "specify --document"):
            index.get_node(self.root, kind="clause", label="10.1")

        item = index.get_node(
            self.root,
            kind="clause",
            label="10.1",
            document_id="ieee80211-2024",
            include_ancestors=True,
        )

        self.assertEqual("ieee80211-2024:clause:10.1", item["node_id"])
        self.assertIn("Block Ack setup behavior", item["text"])
        self.assertEqual("10", item["ancestors"][0]["label"])

    def test_children_and_source_span_locator_are_exact(self):
        parent = index.get_node(
            self.root,
            kind="clause",
            label="10",
            document_id="ieee80211-2024",
            include_children=True,
        )
        self.assertEqual(["10.1"], [child["label"] for child in parent["children"]])

        locator = parent["source_spans"][0]["locator"]
        span = index.get_source_span(self.root, locator, context_characters=5)
        self.assertEqual(parent["text"], span["text"])
        self.assertIn("context", span)

    def test_search_returns_canonical_nodes_and_exact_label_first(self):
        results = index.search(
            self.root, "Block Ack setup", document_id="ieee80211-2024"
        )
        self.assertEqual("10.1", results[0]["label"])
        self.assertIn("Block Ack setup", results[0]["snippet"])

        exact = index.search(self.root, "clause 10.1")
        self.assertTrue(all(result["label"] == "10.1" for result in exact[:2]))

    def test_lint_exposes_missing_parent_without_fabricating_link(self):
        report = index.lint(
            self.root, document_id="ieee80211-2024", minimum_severity="info"
        )
        codes = {finding["code"] for finding in report["findings"]}
        self.assertIn("missing-parent", codes)
        orphan = index.get_node(
            self.root,
            kind="clause",
            label="11.2",
            document_id="ieee80211-2024",
        )
        self.assertIsNone(orphan["parent_id"])

    def test_citation_review_keeps_the_printed_reference_unresolved(self):
        doc = self.base.document_id
        text = "1. Overview\nSee 9.9.\n2. Other material\nSee 9.9.\n"
        self.layout.text(doc).write_text(text, encoding="utf-8")
        analysis = structure.analyze_structure(self.base, [(1, text)])
        _, refs = semantics.analyze_semantics({doc: analysis})
        self.analyses[doc] = analysis
        refs[self.amendment.document_id] = ()
        index.build_index(self.layout, self.manifest, self.analyses, refs)
        target = f"{doc}:clause:2"
        missing = f"{doc}:clause:7"
        review = ((text.index("9.9"),), "9.9", "related", "Compare the other heading.", (target, missing))

        def outgoing(label):
            return index.references(self.root, document_id=doc, kind="clause", label=label)["references"][0]

        with (mock.patch.dict(index.editions.CITATION_REVIEWS, {doc: (review,)}),
              mock.patch.dict(index.editions.REVIEW_PDFS, {doc: HASH}),
              mock.patch.dict(index.editions.REVIEW_TEXTS, {doc: hashlib.sha256(text.encode()).hexdigest()})):
            item = outgoing("1")
            self.assertEqual(item["status"], "unresolved")
            self.assertEqual(item["raw_text"], "9.9")
            self.assertIsNone(item["target_node_id"])
            self.assertIsNone(item["target"])
            self.assertEqual(item["citation_review"]["passages"][0]["node_id"], target)
            self.assertEqual(item["citation_review"]["unavailable"], [missing])
            self.assertEqual(index.referenced_by(self.root, node_id=target)["total"], 0)
            self.assertNotIn("citation_review", outgoing("2"))
            with mock.patch.dict(index.editions.REVIEW_PDFS, {doc: "c" * 64}):
                self.assertNotIn("citation_review", outgoing("1"))
            self.layout.text(doc).write_text(text.replace("Overview", "Abstract"), encoding="utf-8")
            self.assertNotIn("citation_review", outgoing("1"))

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS IEEE corpus")
    def test_corrigendum_applies_only_to_the_note_it_amends(self):
        root = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        doc = "ieee8021as-2020"
        for label, expected in (("12.5.1.2", "corrigendum"), ("12.5.1.4.5", "related")):
            result = index.references(root, kind="clause", label=label, document_id=doc)
            ref, = [r for r in result["references"] if r["raw_text"] == "6.3.3.2"]
            self.assertEqual(ref["status"], "unresolved")
            self.assertIsNone(ref["target_node_id"])
            review = ref["citation_review"]
            self.assertEqual(review["verdict"], expected)
            self.assertEqual(review["passages"][0]["node_id"], f"{doc}:clause:6.4.3.2")
            if expected == "corrigendum":
                self.assertEqual(review["passages"][1]["node_id"], "ieee8021as-2020-cor1-2021:clause:12.5.1.2")

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS archive")
    def test_ieee_historical_reference_does_not_move_to_newer_nist_revision(self):
        ieee = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        source = "ieee80211-2024:clause:12.11.2.3.3"
        target = "nist-sp-800-56a-r2:clause:5.6.2.3"
        outgoing = index.references(ieee, node_id=source)["references"]
        row, = [r for r in outgoing if r.get("target_index") == "nist"]
        self.assertEqual(row["target_node_id"], target)
        incoming = index.referenced_by(ieee.parent / "nist", node_id=target)
        self.assertEqual(incoming["total"], 11)
        self.assertIn(row["reference_id"], {r["reference_id"] for r in incoming["references"]})

    def test_refs_and_referenced_by_use_resolved_relational_edges(self):
        outgoing = index.references(
            self.root,
            kind="clause",
            label="10.1",
            document_id="ieee80211-2024",
        )
        self.assertEqual(1, outgoing["total"])
        self.assertEqual("resolved", outgoing["references"][0]["status"])
        self.assertEqual(
            "ieee80211-2024:clause:11.2",
            outgoing["references"][0]["target_node_id"],
        )

        incoming = index.referenced_by(
            self.root,
            kind="clause",
            label="11.2",
            document_id="ieee80211-2024",
        )
        self.assertEqual(2, incoming["total"])
        self.assertEqual(
            {
                "ieee80211-2024:clause:10.1",
                "ieee80211be-2024:clause:10.1",
            },
            {
                reference["source_node_id"]
                for reference in incoming["references"]
            },
        )

    def test_reference_query_verifies_raw_source_span_hash(self):
        result = index.references(
            self.root,
            kind="clause",
            label="10.1",
            document_id="ieee80211-2024",
        )
        span = result["references"][0]["source_span"]
        path = self.layout.text("ieee80211-2024")
        text = path.read_text(encoding="utf-8")
        start = span["start_offset"]
        replacement = "X" if text[start] != "X" else "Y"
        path.write_text(text[:start] + replacement + text[start + 1 :], encoding="utf-8")

        with self.assertRaisesRegex(index.StandardsIndexError, "hash mismatch"):
            index.references(
                self.root,
                kind="clause",
                label="10.1",
                document_id="ieee80211-2024",
            )

    def test_define_is_case_insensitive_and_requires_document_when_ambiguous(self):
        with self.assertRaisesRegex(index.StandardsIndexError, "specify --document"):
            index.define(self.root, "association")

        definition = index.define(
            self.root, "Association", document_id="ieee80211-2024"
        )
        self.assertEqual("definition", definition["kind"])
        self.assertEqual("association", definition["label"])
        self.assertTrue(definition["text"].startswith("association:"))

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS IEEE corpus")
    def test_gtk_definitions_remain_distinct(self):
        root = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        doc, term = "ieee80211-2020", "group temporal key (GTK)"
        with self.assertRaisesRegex(index.StandardsIndexError, r"--occurrence 1.*163.*--occurrence 2.*184"):
            index.define(root, term, document_id=doc)
        first = index.define(root, "Group   temporal key (gtk)", document_id=doc, occurrence=1)
        second = index.get_node(root, kind="definition", label=term, document_id=doc, occurrence=2)
        self.assertEqual((first["page_start"], second["page_start"]), (163, 184))
        self.assertIn("group master key", first["text"])
        self.assertIn("Data frames", second["text"])
        for n, result in enumerate((first, second), 1):
            self.assertEqual(result["type"], "reviewed-definition")
            self.assertEqual((result["occurrence"], result["occurrence_count"]), (n, 2))
            self.assertTrue(result["text"].startswith(term + ":"))
            self.assertNotIn("\n\n", result["text"])
            self.assertNotIn("node_id", result)

    @unittest.skipUnless(os.environ.get("RODAS_STANDARDS_CORPUS"), "requires RODAS archive")
    def test_reviewed_citations_link_in_both_directions(self):
        ieee = Path(os.environ["RODAS_STANDARDS_CORPUS"])
        etsi = ieee.parent / "etsi"
        source = "etsi-en-303797-v2.1.1:clause:4.3.5"
        refs = index.references(etsi, node_id=source)["references"]
        self.assertEqual([r["target_node_id"] for r in refs if r.get("target_index") == "ieee"],
                         [f"ieee80211bd-2022:table:32-{i}" for i in (6, 8, 20)])
        incoming = index.referenced_by(ieee, node_id="ieee80211bd-2022:table:32-8", limit=1)
        self.assertEqual(incoming["references"][0]["source_node_id"], source)
        self.assertEqual(incoming["references"][0]["target"]["page_start"], 91)
        incoming = index.referenced_by(ieee, node_id="ieee1588-2019:clause:3.1.81")
        self.assertIn("ieee8021as-2020", {r["source"]["document_id"] for r in incoming["references"]})

    def test_definition_occurrence_requires_document_and_repeated_term(self):
        with self.assertRaisesRegex(ValueError, "--document"):
            index.define(self.root, "association", occurrence=1)
        with self.assertRaisesRegex(ValueError, "--occurrence"):
            index.define(self.root, "association", document_id=self.base.document_id, occurrence=1)

    def test_index_stores_relations_but_not_a_second_copy_of_node_text(self):
        connection = index.sqlite3.connect(self.layout.index)
        try:
            node_columns = {
                row[1] for row in connection.execute("PRAGMA table_info(nodes)")
            }
            fts_sql = connection.execute(
                "SELECT sql FROM sqlite_master WHERE name = 'node_fts'"
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertNotIn("text", node_columns)
        self.assertIn("content=''", fts_sql)

    def test_document_counts_do_not_multiply_relations(self):
        counts = index.document_counts(self.root)
        self.assertEqual(
            len(self.analyses[self.base.document_id].nodes),
            counts[self.base.document_id]["nodes"],
        )
        self.assertEqual(
            len(self.analyses[self.base.document_id].occurrences),
            counts[self.base.document_id]["occurrences"],
        )
        self.assertEqual(
            len(self.references[self.base.document_id]),
            counts[self.base.document_id]["references"],
        )


if __name__ == "__main__":
    unittest.main()
