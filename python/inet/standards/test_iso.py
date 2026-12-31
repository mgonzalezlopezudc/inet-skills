import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from . import model, processor, semantics, structure
except ImportError:
    import model
    import processor
    import semantics
    import structure


DOCUMENT = processor.ISO_11898_1_2024_ID
PDF = processor.ISO_11898_1_2024_PDF


class IsoStandardsTest(unittest.TestCase):
    def test_discovers_publication_and_checks_the_edition_on_its_cover(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PDF
            path.touch()
            bosch = path.parent / "bosch-can-spec-2.0.pdf"
            bosch.touch()
            self.assertCountEqual(processor.discover_pdfs(path.parent), [path, bosch])
            self.assertNotEqual(processor.profile_for_pdf(bosch).document_id, DOCUMENT)
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "91"}), \
                 mock.patch.object(processor, "extract_pdf_pages") as extract:
                extract.return_value = [(2, "ISO 11898-1\nSecond edition\n2015-12")]
                with self.assertRaisesRegex(ValueError, "PDF cover does not match"):
                    processor.expected_document(path, None)
                extract.return_value = [(2, "ISO 11898-1\nThird edition\n2024-05")]
                document = processor.expected_document(path, None)
                extract.assert_called_with(path, (2,), 91)
                self.assertEqual((document.document_id, document.revision), (DOCUMENT, "2024"))

    def test_extraction_removes_running_watermarks_and_keeps_body_alignment(self):
        completed = subprocess.CompletedProcess(
            args=[], returncode=0,
            stdout=(
                b"      ISO 11898-1:2024(en)\n"
                b" Copyrighted material licensed to Example.\n"
                b"    1 Scope\n    The body text.\n"
                b"No further reproduction or distribution permitted.|Printed / viewed by: Example\n"
                b"           \xef\xbb\xbf\n           1\n\f"
            ), stderr=b"",
        )
        with mock.patch.object(processor, "run_command", return_value=completed):
            pages = processor.extract_pdf_pages(Path(PDF), (8,), 91)
        self.assertEqual(pages, [(8, "    1 Scope\n    The body text.")])

    def test_partial_extraction_indexes_body_headings_and_resolves_local_references(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title="ISO 11898-1:2024", revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=91,
            extracted_pdf_pages=(8, 9, 10),
        )
        contents = [(4, (
            "Contents\n3   Terms and definitions .... 1\n4   Symbols .... 2\n"
            "5   Frame handling .... 2\n5.1   Frame format .... 2\n"
            "Annex A (normative) Responder frame\n"
            "  format .... 3\nA.1   Timing .... 3\n"
        ))]
        pages = [
            (8, "3 Terms and definitions\n\n3.1\nframe\na group of bits\n"),
            (9, (
                "4 Symbols\n\n5 Frame handling\n\n5.1 Frame format\n\n"
                "5.1.1   Field layout\n\nSee Table 1 and Figure 1. See A.1.\n"
                "5.1.2 describes the next item.\n"
                "5.1.3    Unrelated column entry   Extra column\n"
                "Table 1 — Fields\n\nFigure 1 — Layout\n"
            )),
            (10, (
                "Annex A\n(normative)\n\nResponder frame format\n\nA.1 Timing\n\n"
                "The calculation is shown in 5.1.1. Details are given in 5.1.1.\n"
                "5.1.1 specifies the field layout.\n"
                "A.1 describes timing.\n"
            )),
        ]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        analyses, references = semantics.analyze_semantics({DOCUMENT: analysis})
        nodes = {(node.kind.value, node.label): node for node in analyses[DOCUMENT].nodes}
        self.assertEqual(nodes["clause", "5.1.1"].source_spans[0].pdf_page_start, 9)
        self.assertEqual(nodes["clause", "5.1.1"].parent_id, f"{DOCUMENT}:clause:5.1")
        self.assertNotIn(("clause", "5.1.2"), nodes)
        self.assertNotIn(("clause", "5.1.3"), nodes)
        self.assertEqual(nodes["clause", "A"].title, "Responder frame format")
        self.assertEqual(nodes["definition", "frame"].parent_id, f"{DOCUMENT}:clause:3.1")
        self.assertEqual(
            {ref.target_node_id for ref in references[DOCUMENT] if ref.status == model.ReferenceStatus.RESOLVED},
            {f"{DOCUMENT}:{target}" for target in ("table:1", "figure:1", "clause:A.1", "clause:5.1.1")},
        )
        self.assertEqual(
            [ref.target_label for ref in references[DOCUMENT] if ref.source_node_id == f"{DOCUMENT}:clause:A.1"],
            ["5.1.1", "5.1.1", "5.1.1", "A.1"],
        )

    def test_caption_and_table_spans_leave_requirements_with_the_clause(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(8, 9),
        )
        contents = [(4, "    1 Scope .... 1\n    2 Other requirements .... 2\n")]
        pages = [
            (8, (
                "    1 Scope\n\n"
                "      Figure 1 — A diagram\n        with a wrapped title\n\n"
                "    Apply the settings in Table 1.\n\n"
                "    Table 1 — Settings\n"
                "      Parameter   Value\n\n      Setting     1\n"
                "    NOTE The value is nominal.\n\n"
                "    NOTE      Compatibility depends on the operating mode.\n\n"
                "    Keep the setting shown in Figure 1.\n"
            )),
            (9, "    2 Other requirements\n\n    Follow the settings above.\n"),
        ]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        analyses, references = semantics.analyze_semantics({DOCUMENT: analysis})
        nodes = {(node.kind.value, node.label): node for node in analyses[DOCUMENT].nodes}

        def node_text(kind, label):
            return "\n".join(
                analysis.text[span.start_offset:span.end_offset]
                for span in nodes[kind, label].source_spans
            )

        self.assertIn("Apply the settings", node_text("clause", "1"))
        self.assertIn("Keep the setting", node_text("clause", "1"))
        self.assertEqual(nodes["figure", "1"].title, "A diagram with a wrapped title")
        self.assertNotIn("Apply", node_text("figure", "1"))
        self.assertIn("NOTE The value is nominal.", node_text("table", "1"))
        self.assertNotIn("Compatibility", node_text("table", "1"))
        self.assertIn("Compatibility", node_text("clause", "1"))
        self.assertNotIn("Keep", node_text("table", "1"))
        self.assertEqual(
            [(ref.source_node_id, ref.target_node_id) for ref in references[DOCUMENT]],
            [(f"{DOCUMENT}:clause:1", f"{DOCUMENT}:{target}") for target in ("table:1", "figure:1")],
        )

    def test_formula_ranges_and_grouped_figure_references(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(8,),
        )
        contents = [(4, "1 Scope .... 1\nAnnex A (normative) Timing .... 1\n")]
        pages = [(8, (
            "1 Scope\n\n"
            "See Figures 20 and 21. Apply Formulae (1) to (4).\n"
            " x = 1             (1)\n x = 2             (2)\n"
            " x = 3             (3)\n x = 4             (4)\n\n"
            "Figure 20 — First diagram\n\nFigure 21 — Second diagram\n"
            "\nAnnex A\n(normative)\n\nTiming\n\n"
            "Apply Formulae (A.1) to (A.3).\n"
            " x = 1             (A.1)\n x = 2             (A.2)\n x = 3             (A.3)\n"
        ))]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        analyses, references = semantics.analyze_semantics({DOCUMENT: analysis})
        formulae = [node for node in analyses[DOCUMENT].nodes if node.kind == model.NodeKind.EQUATION]
        self.assertEqual([node.label for node in formulae], ["1", "2", "3", "4", "A.1", "A.2", "A.3"])
        self.assertEqual(
            [node.parent_id for node in formulae],
            [f"{DOCUMENT}:clause:1"] * 4 + [f"{DOCUMENT}:clause:A"] * 3,
        )
        self.assertEqual(
            {ref.target_node_id for ref in references[DOCUMENT]},
            {f"{DOCUMENT}:{label}" for label in (
                "figure:20", "figure:21", "equation:1", "equation:2", "equation:3", "equation:4",
                "equation:A.1", "equation:A.2", "equation:A.3",
            )},
        )
        self.assertEqual(
            [(ref.raw_text, ref.target_label) for ref in references[DOCUMENT] if ref.range_implied],
            [("Formulae (1) to (4)", "2"), ("Formulae (1) to (4)", "3"), ("Formulae (A.1) to (A.3)", "A.2")],
        )

    def test_last_bibliography_entry_ends_before_back_matter(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=11,
        )
        contents = [(4, "1 Scope .... 1\nBibliography .... 2\n")]
        pages = [
            (8, "1 Scope\n\nDocument text.\n"),
            (9, "  Bibliography\n\n  [1]   A cited standard.\n"),
            (10, ""),
            (11, "Publisher information."),
        ]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        scope, entry = analysis.nodes
        span = entry.source_spans[0]
        self.assertIsNone(entry.parent_id)
        self.assertEqual((span.pdf_page_start, span.pdf_page_end), (9, 9))
        self.assertEqual(analysis.text[span.start_offset:span.end_offset], "[1]   A cited standard.")
        self.assertEqual(scope.source_spans[0].pdf_page_end, 8)

    def test_clause_reference_columns_rules_and_overlapping_patterns(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(8,),
        )
        contents = [(4, (
            "1 Scope .... 1\n1.1 Rules .... 1\n1.2 Timing .... 1\n"
            "Annex C (informative) Examples .... 1\n"
        ))]
        pages = [(8, (
            "1 Scope\n\n"
            "Subclause 1.1 specifies the rule set. See rule h) in\n"
            "    1.1.\n"
            "Rule c) in 1.1 of ISO 11898-2 describes an external rule.\n\n"
            "1.1 Rules\n\nApply the relevant rule.\n\n"
            "1.2 Timing\n\nApply the timing limit.\n\n"
            "Annex C\n(informative)\n\nExamples\n\n"
            "Table C.1 — Options\n"
            "Function               Described in subclause\n"
            "Rule selection         1.1\n"
            "Time limit             1.2\n\n"
            "Table C.2 — Settings\n"
            "Mode                   Ratio\n"
            "Example                1.1\n"
        ))]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        references = by_document[DOCUMENT]
        self.assertEqual(
            [(ref.raw_text, ref.target_label, ref.status) for ref in references
             if ref.source_node_id == f"{DOCUMENT}:clause:1"],
            [
                ("Subclause 1.1", "1.1", model.ReferenceStatus.RESOLVED),
                ("rule h) in 1.1", "1.1", model.ReferenceStatus.RESOLVED),
                ("Rule c) in 1.1", "1.1", model.ReferenceStatus.UNRESOLVED),
            ],
        )
        self.assertEqual(
            [(ref.source_node_id, ref.raw_text, ref.target_node_id) for ref in references
             if ref.source_node_id.startswith(f"{DOCUMENT}:table:")],
            [(f"{DOCUMENT}:table:C.1", label, f"{DOCUMENT}:clause:{label}") for label in ("1.1", "1.2")],
        )

    def test_grouped_clause_citations_include_annex_labels(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(8,),
        )
        contents = [(4, (
            "1 Scope .... 1\n1.1 Timing .... 1\n1.2 Recovery .... 1\n"
            "Annex A (normative) Responder timing .... 1\n"
        ))]
        pages = [(8, (
            "1 Scope\n\n"
            "See 1.1 and 1.2. See\n suspend transmission in 1.1 and A.1.\n"
            "According to A.1, the recovery action applies. See A.1 and 1.2.\n"
            "See 1.1 and 1.2 of ISO 11898-2.\n\n"
            "See A.1 and 1.1 of ISO 11898-2.\n\n"
            "The timing limit is specified\n in 1.1.\n"
            "Follow the relevant specification of FBFF in 1.2.\n\n"
            "1.1 Timing\n\nObserve the timing limit.\n\n"
            "1.2 Recovery\n\nResume after recovery.\n\n"
            "Annex A\n(normative)\n\nResponder timing\n\n"
            "A.1 Timing rule\n\nApply the relevant timing rule.\n"
        ))]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        references = by_document[DOCUMENT]
        self.assertEqual(
            [(ref.raw_text, ref.target_label) for ref in references
             if ref.status == model.ReferenceStatus.RESOLVED],
            [
                ("1.1", "1.1"), ("1.2", "1.2"),
                ("1.1", "1.1"), ("A.1", "A.1"),
                ("A.1", "A.1"),
                ("See A.1", "A.1"), ("1.2", "1.2"),
                ("1.1", "1.1"), ("1.2", "1.2"),
            ],
        )
        self.assertEqual(
            [ref.target_label for ref in references if ref.status == model.ReferenceStatus.UNRESOLVED],
            ["1.1", "1.2", "A.1", "1.1"],
        )

    def test_glossary_entries_with_layout_gaps_and_parenthesized_links(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(8,),
        )
        contents = [(4, "3 Terms and definitions .... 1\n4 Symbols .... 1\n")]
        pages = [(8, (
            "3 Terms and definitions\n\n"
            "3.1\nframe\na group of bits\n\n"
            "3.2\nspecial frame\na frame (3.1) using the special format (3.3)\n\n"
            "3.3\n\n\n\n"
            "special format\n\n     SPF\nformat for frames (3.1)\n\n"
            "4 Symbols\n"
        ))]
        analysis = structure.analyze_structure(document, pages, contents_pages=contents)
        analyses, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        definition = next(
            node for node in analyses[DOCUMENT].nodes
            if node.kind == model.NodeKind.DEFINITION and node.label == "special format"
        )
        self.assertEqual(definition.parent_id, f"{DOCUMENT}:clause:3.3")
        self.assertEqual(definition.source_spans[0].pdf_page_start, 8)
        abbreviation = next(
            node for node in analyses[DOCUMENT].nodes
            if node.kind == model.NodeKind.DEFINITION and node.label == "SPF"
        )
        self.assertEqual(abbreviation.parent_id, definition.parent_id)
        self.assertEqual(abbreviation.source_spans, definition.source_spans)
        self.assertEqual(
            [(ref.source_node_id, ref.raw_text, ref.target_node_id) for ref in by_document[DOCUMENT]],
            [
                (f"{DOCUMENT}:clause:3.2", "(3.1)", f"{DOCUMENT}:clause:3.1"),
                (f"{DOCUMENT}:clause:3.2", "(3.3)", f"{DOCUMENT}:clause:3.3"),
                (f"{DOCUMENT}:clause:3.3", "(3.1)", f"{DOCUMENT}:clause:3.1"),
            ],
        )

    def test_introduction_owns_its_figure_and_citation(self):
        document = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="2024",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF,
            source_sha256="a" * 64, pdf_page_count=9,
            extracted_pdf_pages=(7,),
        )
        pages = [(7, "Introduction\n\nFigure 1 presents the layers.\n\nFigure 1 — Layer model")]
        analysis = structure.analyze_structure(document, pages)
        analyses, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        introduction, figure = analyses[DOCUMENT].nodes
        self.assertEqual(introduction.node_id, f"{DOCUMENT}:clause:introduction")
        self.assertEqual(figure.parent_id, introduction.node_id)
        self.assertEqual(
            [(ref.source_node_id, ref.target_node_id, ref.source_span.pdf_page_start)
             for ref in by_document[DOCUMENT]],
            [(introduction.node_id, figure.node_id, 7)],
        )


if __name__ == "__main__":
    unittest.main()
