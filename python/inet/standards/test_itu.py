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


DOCUMENT = "itu-r-m1371-6"


def analyze(*body_pages):
    document = model.StandardDocument(
        document_id=DOCUMENT, title=DOCUMENT, revision="6",
        kind=model.DocumentKind.BASE_STANDARD, source_path=f"{DOCUMENT}.pdf",
        source_sha256="a" * 64, pdf_page_count=len(body_pages),
    )
    return structure.analyze_structure(document, enumerate(body_pages, 1))


class PublisherOutlineTest(unittest.TestCase):
    def analyze(self, key, text, *titles):
        document = model.StandardDocument(
            document_id=key, title=key, revision="test",
            kind=model.DocumentKind.BASE_STANDARD, source_path=f"{key}.pdf",
            source_sha256="b" * 64, pdf_page_count=1,
        )
        return structure.analyze_structure(
            document, [(1, text)], outline=[(1, title) for title in titles],
        ).nodes

    def test_annex_labels_and_dotted_contents(self):
        nodes = self.analyze(
            "itu-r-m1371-5", "recommends\nAnnex 9\n1 Example ... 5\n1 Example\nBody",
            "Annex 9", "1 Example",
        )
        self.assertEqual([node.label for node in nodes], ["recommends", "A9", "A9-1"])
        self.assertEqual(nodes[-1].parent_id, "itu-r-m1371-5:clause:A9")

    def test_rfc_anchors(self):
        nodes = self.analyze("rfc9171", "4. Blocks\n4.1. Data\nAppendix A. Changes",
                             "4. Blocks", "4.1. Data", "Appendix A. Changes")
        self.assertEqual(nodes[1].parent_id, "rfc9171:clause:4")
        self.assertEqual(nodes[-1].label, "A")
        for text in ["4.1. Other", "4. Title\n4. Title"]:
            with self.assertRaisesRegex(ValueError, "anchors"):
                self.analyze("rfc9171", text, "4. Title")

    def test_numbered_lists_and_appendix_children(self):
        nodes = self.analyze(
            "rfc9173", "2. Requirements Language\n2. Another item\nAppendix A. Examples\nA.1. First",
            "2. Requirements Language", "Appendix A. Examples", "A.1. First",
        )
        self.assertEqual([node.label for node in nodes], ["2", "A", "A.1"])
        self.assertEqual(nodes[-1].parent_id, "rfc9173:clause:A")
        with self.assertRaisesRegex(ValueError, "anchors"):
            self.analyze("rfc9173", "2. Item\n2. Other", "2. Absent")

    def test_imo_section_and_footnote(self):
        nodes = self.analyze("imo-msc-593-111", "1    Scope\n1.1 Text\n1", "1 Scope")
        self.assertEqual([node.title for node in nodes], ["Scope"])

    def test_rfc_editor_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rfc791.txt"
            path.write_text("1. INTRODUCTION .... 1\f    1. INTRODUCTION\n1.1. Motivation\f\n")
            pages = processor.rfc_text_pages(path)
            self.assertEqual(len(pages), 2)
            self.assertEqual(processor.rfc_text_outline("rfc791", pages),
                             ((2, "1. INTRODUCTION"), (2, "1.1. Motivation")))
            with self.assertRaisesRegex(ValueError, "reviewed RFC Editor text"):
                processor.expected_document(path, None)
            with self.assertRaisesRegex(ValueError, "complete document"):
                processor.expected_document(path, (1,))

    def test_rfc_section_indentation(self):
        pages = [(1, "1. Introduction\n   1.1  Hosts\n         3.3.7 for details")]
        self.assertEqual(processor.rfc_text_outline("rfc1122", pages),
                         ((1, "1. Introduction"), (1, "1.1 Hosts")))
        self.assertEqual(processor.rfc_text_outline("rfc3626", pages), ((1, "1. Introduction"),))

    def test_reviewed_pdf_and_appendix_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            key = processor.RR_VOLUME_2
            path = Path(directory) / f"{key}.pdf"
            path.touch()
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "811"}):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    processor.expected_document(path, None)
                with mock.patch.object(processor.corpus, "sha256_file",
                                       return_value=processor.OUTLINE_SOURCES[key][0]):
                    document = processor.expected_document(path, None)
                    self.assertEqual(document.extracted_pdf_pages, tuple(range(332, 338)))
                    with self.assertRaisesRegex(ValueError, "omit --pages"):
                        processor.expected_document(path, (331, 332))


class ItuStandardsTest(unittest.TestCase):
    def test_profile_requires_the_reviewed_edition(self):
        profile = processor.profile_for_pdf(Path(f"{DOCUMENT}.pdf"))
        self.assertEqual(profile.document_id, DOCUMENT)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"{DOCUMENT}.pdf"
            path.touch()
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "156"}), \
                 mock.patch.object(processor, "extract_pdf_pages", return_value=[
                     (1, "    Recommendation ITU-R M.1371-5\n    (02/2014)"),
                 ]) as extract:
                with self.assertRaisesRegex(ValueError, "PDF cover does not match"):
                    processor.expected_document(path, None)
                extract.return_value = [(1, "    Recommendation ITU-R M.1371-6\n    (02/2026)")]
                self.assertEqual(processor.expected_document(path, None).revision, "6")

    def test_clauses_and_continuation_use_physical_pages(self):
        analysis = analyze(
            "Contents\nA2-3 Link layer ........ 2\n",
            "    Annex 2\n\n    Link specification\n    and framing\n\n"
            "A2-3 Link layer\nA2-3.1Framing\n  This is the protocol body.\n"
            "    TABLE 46 16\n        Number of\n  Parameter    Description\n    Some field data.\n",
            "    TABLE 46 (end)\n    More field data.\n"
            "    FIGURE 11\n    Reporting across channels\n",
        )
        nodes = {(node.kind.value, node.label): node for node in analysis.nodes}
        self.assertEqual(nodes["clause", "A2"].title, "Link specification and framing")
        self.assertEqual(nodes["clause", "A2-3"].parent_id, f"{DOCUMENT}:clause:A2")
        self.assertEqual(nodes["clause", "A2-3.1"].title, "Framing")
        self.assertEqual(nodes["clause", "A2-3"].source_spans[0].pdf_page_start, 2)
        table = nodes["table", "46"]
        self.assertEqual(table.title, "Table 46")
        self.assertEqual(table.parent_id, f"{DOCUMENT}:clause:A2-3.1")
        self.assertEqual([span.pdf_page_start for span in table.source_spans], [2, 3])
        self.assertEqual([span.pdf_page_end for span in table.source_spans], [2, 3])
        self.assertEqual(nodes["figure", "11"].title, "Reporting across channels")

    def test_caption_footnote_requires_coordinate_evidence(self):
        text = "  TABLE 4616\n\n16 Notes for this table.\n"
        bbox = b"""
        <html xmlns="http://www.w3.org/1999/xhtml">
          <word xMin="0" xMax="10" yMin="0" yMax="12">TABLE</word>
          <word xMin="12" xMax="18" yMin="0" yMax="12">46</word>
          <word xMin="18" xMax="22" yMin="0" yMax="7">16</word>
        </html>
        """
        with mock.patch.object(processor, "run_command") as run:
            run.return_value.stdout = bbox
            actual = processor.separate_reference_footnotes(
                Path(f"{DOCUMENT}.pdf"), 107, text, numeric_caption_labels=True,
            )
            self.assertEqual(actual, text.replace("4616", "46 16"))
            run.return_value.stdout = bbox.replace(b'yMax="7"', b'yMax="12"')
            actual = processor.separate_reference_footnotes(
                Path(f"{DOCUMENT}.pdf"), 107, text, numeric_caption_labels=True,
            )
            self.assertEqual(actual, text)

    def test_prefixed_shorthand_and_object_references(self):
        analysis = analyze(
            "    Annex 2\n\n    Link layer\n\n"
            "A2-3 General\nA2-3.1 Details\n"
            "See § A2-3.1, § 3.1, § A2-\n 3.1 and Figs 1\nand 2. "
            "Annex 7 defines the payloads. Compare Annex 2 of Rec. ITU-R M.1084-5.\n"
            "    FIGURE 1\n    First example\n\n    FIGURE 2\n    Second example\n",
            "    Annex 6\n\n    Class B\n\nA6-4 Medium access\n"
            "    TABLE 42\n    Supported messages\n  Annex 7 reference\n"
            "  Example    § 3.1\n  Another example    § 3. 16\n",
            "    Annex 7\n\n    Messages\n\nA7-3 Encodings\nA7-3.1 Types\nA7-3.16 Position reports\n",
        )
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        references = by_document[DOCUMENT]
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in references
             if ref.source_node_id == f"{DOCUMENT}:clause:A2-3.1"],
            [
                ("A2-3.1", f"{DOCUMENT}:clause:A2-3.1"),
                ("§ 3.1", f"{DOCUMENT}:clause:A2-3.1"),
                ("A2- 3.1", f"{DOCUMENT}:clause:A2-3.1"),
                ("Figs 1", f"{DOCUMENT}:figure:1"),
                ("2", f"{DOCUMENT}:figure:2"),
                ("Annex 7", f"{DOCUMENT}:clause:A7"),
                ("Annex 2", None),
            ],
        )
        self.assertIn(
            ("§ 3.1", f"{DOCUMENT}:clause:A7-3.1"),
            [(ref.raw_text, ref.target_node_id) for ref in references
             if ref.source_node_id == f"{DOCUMENT}:table:42"],
        )
        self.assertIn(
            ("§ 3. 16", f"{DOCUMENT}:clause:A7-3.16"),
            [(ref.raw_text, ref.target_node_id) for ref in references
             if ref.source_node_id == f"{DOCUMENT}:table:42"],
        )

    def test_figure_citation_does_not_resolve_to_a_clause_with_the_same_label(self):
        analysis = analyze(
            "A2-2 Transmitter mask\nSee Fig. A2-2 and § A2-2.\n",
        )
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        figure, clause = by_document[DOCUMENT]
        self.assertEqual((figure.raw_text, figure.target_kind, figure.target_label),
                         ("Fig. A2-2", model.NodeKind.FIGURE, "A2-2"))
        self.assertEqual(figure.status, model.ReferenceStatus.UNRESOLVED)
        self.assertEqual(clause.target_node_id, f"{DOCUMENT}:clause:A2-2")

    def test_numeric_range_links_every_table_with_a_real_source_span(self):
        analysis = analyze(
            "    Annex 2\n\n    Link layer\n\n"
            "A2-3 General\nThe settings are listed in Tables 3 to 5.\n"
            "    TABLE 3\n    First\n\n    TABLE 4\n    Second\n\n    TABLE 5\n    Third\n",
        )
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in by_document[DOCUMENT]],
            [
                ("Tables 3", f"{DOCUMENT}:table:3"),
                ("Tables 3 to 5", f"{DOCUMENT}:table:4"),
                ("5", f"{DOCUMENT}:table:5"),
            ],
        )
        interior = by_document[DOCUMENT][1]
        self.assertTrue(interior.range_implied)
        self.assertEqual(model.CrossReference.from_dict(interior.to_dict()), interior)
        self.assertEqual(model.parse_reference_id(interior.reference_id), (
            DOCUMENT, interior.source_span.start_offset, interior.source_span.end_offset,
        ))

    def test_recommendations_and_prose_after_figure_belong_to_clauses(self):
        source = analyze(
            "The ITU Radiocommunication Assembly\n    recommends\n1  Follow Annex 2.\n",
            "    Annex 2\n\n    Link layer\n\n"
            "A2-3 Packet format\nSee Fig. 6.\n\n"
            "    FIGURE 6\n\nThe full packet takes one slot. See § A2-3.1.\n"
            "A2-3.1 Training sequence\n",
        )
        analyses, references = semantics.analyze_semantics({DOCUMENT: source})
        nodes = {node.label: node for node in analyses[DOCUMENT].nodes}
        self.assertEqual(nodes["recommendations"].source_spans[0].pdf_page_start, 1)
        self.assertIn(
            (f"{DOCUMENT}:clause:recommendations", f"{DOCUMENT}:clause:A2"),
            [(ref.source_node_id, ref.target_node_id) for ref in references[DOCUMENT]],
        )
        for label, expect in [("A2-3", True), ("6", False)]:
            parts = [source.text[span.start_offset:span.end_offset] for span in nodes[label].source_spans]
            self.assertEqual(any("packet takes one slot" in part for part in parts), expect)
        self.assertIn(
            (f"{DOCUMENT}:clause:A2-3", f"{DOCUMENT}:clause:A2-3.1"),
            [(ref.source_node_id, ref.target_node_id) for ref in references[DOCUMENT]],
        )

    def test_wrapped_title_excludes_identified_superscript(self):
        analysis = analyze(
            "A2-3   Priority of channel management\n"
            "       commands [6]\n"
            "The first paragraph contains the requirement.\n",
        )
        self.assertEqual(analysis.nodes[0].title, "Priority of channel management commands")

    def test_partial_selection_does_not_assign_objects_across_an_omitted_page(self):
        complete = analyze("A2-3 Packet format\n", "A2-4 Scheduling\n", "    FIGURE 11\n")
        partial = model.StandardDocument(
            document_id=DOCUMENT, title=DOCUMENT, revision="6",
            kind=model.DocumentKind.BASE_STANDARD, source_path=f"{DOCUMENT}.pdf",
            source_sha256="a" * 64, pdf_page_count=3, extracted_pdf_pages=(1, 3),
        )
        analysis = structure.analyze_structure(partial, (
            (1, "A2-3 Packet format\n"),
            (3, "    FIGURE 11\n\nUse the allocated slot.\n"),
        ))
        nodes = {node.label: node for node in analysis.nodes}
        self.assertEqual(complete.nodes[-1].parent_id, f"{DOCUMENT}:clause:A2-4")
        self.assertIsNone(nodes["11"].parent_id)
        self.assertEqual([span.pdf_page_end for span in nodes["A2-3"].source_spans], [1])

    def test_table_notes_stay_with_table_and_trailing_prose_returns_to_clause(self):
        analysis = analyze(
            "A6-4 Scheduled transmissions\n"
            "    TABLE 41\n    Access parameters\n"
            " Parameter    Description\n Count        Maximum candidates\n\n"
            "Notes to Table 41: The count includes all candidates.\n\n"
            "The algorithm follows Fig. 37.\n"
            "    FIGURE 37\n",
        )
        nodes = {node.label: node for node in analysis.nodes}
        table = nodes["41"]
        span = table.source_spans[0]
        self.assertIn("Notes to Table 41", analysis.text[span.start_offset:span.end_offset])
        self.assertNotIn("The algorithm", analysis.text[span.start_offset:span.end_offset])
        _, by_document = semantics.analyze_semantics({DOCUMENT: analysis})
        self.assertIn(
            (f"{DOCUMENT}:clause:A6-4", f"{DOCUMENT}:figure:37"),
            [(ref.source_node_id, ref.target_node_id) for ref in by_document[DOCUMENT]],
        )

    def test_annex_5_steps_remain_with_their_figure_across_a_page_break(self):
        analysis = analyze(
            "    Annex 5\n\n    Sequencing\n\n    FIGURE 28\n",
            "Step 6: Return the acknowledgement.\n"
            "Step 7: Resume delivery.\n\n"
            "The application can send another request.\n",
        )
        nodes = {node.label: node for node in analysis.nodes}
        span = nodes["28"].source_spans[0]
        figure_text = analysis.text[span.start_offset:span.end_offset]
        self.assertIn("Step 6", figure_text)
        self.assertIn("Step 7", figure_text)
        self.assertNotIn("another request", figure_text)
        self.assertEqual((span.pdf_page_start, span.pdf_page_end), (1, 2))
        clause_span = nodes["A5"].source_spans[-1]
        self.assertIn("another request", analysis.text[clause_span.start_offset:clause_span.end_offset])

    def test_heading_footnote_is_separated_only_in_the_heading(self):
        body = "An unrelated intervals10 token.\nA6-3.5.2 Information reporting intervals10\n\n10 1 nautical mile.\n"
        bbox = b"""
        <html xmlns="http://www.w3.org/1999/xhtml">
          <word xMin="0" xMax="10" yMin="0" yMax="12">intervals</word>
          <word xMin="10" xMax="14" yMin="0" yMax="7">10</word>
        </html>
        """
        with mock.patch.object(processor, "run_command") as run:
            run.return_value.stdout = bbox
            actual = processor.separate_reference_footnotes(
                Path(f"{DOCUMENT}.pdf"), 84, body, numeric_caption_labels=True,
            )
        self.assertIn("An unrelated intervals10 token.", actual)
        self.assertIn("A6-3.5.2 Information reporting intervals [10]", actual)

    def test_itu_symbol_font_is_normalized_in_extracted_text(self):
        with mock.patch.object(processor, "run_command") as run:
            run.return_value.stdout = "Limits: \uf0a3 2 knots, \uf0b1 4 \uf06ds.\f".encode()
            pages = processor.extract_pdf_pages(Path(f"{DOCUMENT}.pdf"), None, 1)
        self.assertEqual(pages, [(1, "Limits: ≤ 2 knots, ± 4 µs.")])

    def test_freshness_change_only_affects_corpora_with_itu_documents(self):
        itu = analyze("A2-3 General\n").document
        self.assertEqual(processor.extraction_record().version, processor.EXTRACTOR_VERSION)
        self.assertEqual(processor.extraction_record([itu]).version, processor.ITU_EXTRACTOR_VERSION)


if __name__ == "__main__":
    unittest.main()
