import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from . import corpus, index, model, processor, semantics, structure
except ImportError:
    import corpus
    import index
    import model
    import processor
    import semantics
    import structure


PROTOCOL = "flexray-protocol-3.0.1"
EPL = "flexray-epl-3.0.1"
CONFORMANCE = "flexray-protocol-conformance-3.0.1"


def analyze(document_id, contents, *body_pages, partial=False):
    pages = list(enumerate((contents, *body_pages), 1))
    document = model.StandardDocument(
        document_id=document_id,
        title=document_id,
        revision="3.0.1",
        kind=model.DocumentKind.BASE_STANDARD,
        source_path=f"{document_id}.pdf",
        source_sha256="a" * 64,
        pdf_page_count=len(pages),
        extracted_pdf_pages=tuple(range(2, len(pages) + 1)) if partial else None,
    )
    return structure.analyze_structure(
        document, pages[1:] if partial else pages, contents_pages=pages[:1],
    )


class FlexRayStandardsTest(unittest.TestCase):
    def test_supporting_document_profile_and_cover_identity(self):
        profile = processor.profile_for_pdf(f"{CONFORMANCE}.pdf")
        self.assertEqual(profile.document_id, CONFORMANCE)
        self.assertEqual(profile.kind, model.DocumentKind.SUPPORTING_DOCUMENT)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"{PROTOCOL}.pdf"
            path.touch()
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "341"}), \
                 mock.patch.object(processor, "extract_pdf_pages", return_value=[(
                     1, "FlexRay Communications System\nProtocol Specification\nVersion 2.1",
                 )]):
                with self.assertRaisesRegex(ValueError, "PDF cover does not match"):
                    processor.expected_document(path, None)

    def test_contents_select_body_headings_and_locate_objects(self):
        analysis = analyze(
            PROTOCOL,
            "Table of Contents\nChapter 1\nFraming ........ 2\n"
            "1.1 A title that wraps\n before the page label ........ 2\n"
            "Appendix B Constraints ........ 3\nB.4 Example limit ........ 3\n"
            "B.5 Body heading is absent ........ 3\n",
            "Chapter 1\nFraming\n1.1 A diagram row\n1.1 A title that wraps\n"
            "        before the page label\n1.2 A numeric diagram label\n"
            "          Figure 1-2: A diagram\n1.1 Repeated prose reference\n",
            "Appendix B\nConstraints\nB.4 Example limit\n           Table B-2: A limit\n",
            partial=True,
        )
        nodes = {(node.kind.value, node.label): node for node in analysis.nodes}
        self.assertEqual(set(nodes), {
            ("clause", "1"), ("clause", "1.1"), ("clause", "B"), ("clause", "B.4"),
            ("figure", "1-2"), ("table", "B-2"),
        })
        section = nodes["clause", "1.1"]
        self.assertEqual(section.title, "A title that wraps before the page label")
        self.assertEqual(section.source_spans[0].pdf_page_start, 2)
        self.assertEqual(nodes["table", "B-2"].parent_id, f"{PROTOCOL}:clause:B.4")
        self.assertIn("contents-heading-not-found", {item.code for item in analysis.diagnostics})

    def test_qualified_refs_do_not_fall_back_to_same_number_in_source(self):
        protocol = analyze(
            PROTOCOL,
            "Chapter 1 Example ........ 2\n1.1 References ........ 2\n1.2 Timing ........ 2\n",
            "Chapter 1\nExample\n1.1 References\n"
            "[EPL10] Electrical physical layer document\n[EPLAN10] Application notes\n"
            "1.2 Timing\nRefer to section\n1.2 in [EPL10]. See [EPLAN10].\n",
        )
        epl = analyze(
            EPL, "CHAPTER 1 CHANNEL ........ 2\n1.2 DELAY ........ 2\n",
            "Chapter 1\nChannel\n1.2 Delay\n",
        )
        analyzed, references = semantics.analyze_semantics({PROTOCOL: protocol, EPL: epl})
        refs = {ref.raw_text: ref for ref in references[PROTOCOL]}
        self.assertEqual(refs["section 1.2"].target_node_id, f"{EPL}:clause:1.2")
        self.assertEqual(refs["[EPLAN10]"].status, model.ReferenceStatus.UNRESOLVED)
        self.assertIn(f"{PROTOCOL}:bibliography:EPL10", {node.node_id for node in analyzed[PROTOCOL].nodes})

        _, references = semantics.analyze_semantics({PROTOCOL: protocol})
        self.assertEqual(references[PROTOCOL][0].status, model.ReferenceStatus.UNRESOLVED)

    def test_conformance_numbered_case_uses_its_body_page(self):
        analysis = analyze(
            CONFORMANCE,
            "1 Introduction ........ 2\n1.2 An example case ........ 3\n",
            "1 Introduction\n1.2 An example case\nThe same heading appears on the wrong page.\n",
            "1.2 An example case\nTest Purpose\nExercise the boundary.\n",
        )
        case = next(node for node in analysis.nodes if node.label == "1.2")
        self.assertEqual(case.source_spans[0].pdf_page_start, 3)

    def test_conformance_describes_in_its_qualified_reference(self):
        case = analyze(
            CONFORMANCE,
            "4 Static tests ........ 2\n4.1 Electrical interface ........ 2\n"
            "4.2 Protocol parameter ........ 2\n",
            "4 Static tests\n4.1 Electrical interface\n"
            "The Electrical Physical Layer Specification [EPL10] describes in its Chapter 10 the interface.\n"
            "4.2 Protocol parameter\n"
            "The Protocol Specification [PS10] describes in its\nAppendix B a device specific parameter.\n",
        )
        epl = analyze(EPL, "Chapter 10 Interface definitions ........ 2\n", "Chapter 10\nInterface definitions\n")
        protocol = analyze(PROTOCOL, "Appendix B Configuration constraints ........ 2\n", "Appendix B\nConfiguration constraints\n")
        _, references = semantics.analyze_semantics({CONFORMANCE: case, EPL: epl, PROTOCOL: protocol})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in references[CONFORMANCE]],
            [("Chapter 10", f"{EPL}:clause:10"), ("Appendix B", f"{PROTOCOL}:clause:B")],
        )

    def test_previous_line_citation_does_not_qualify_an_unrelated_heading(self):
        epl = analyze(
            EPL,
            "Chapter 1 Introduction ........ 2\n1.8 Revision history ........ 2\n"
            "Chapter 8 Electrical bus driver ........ 3\n",
            "Chapter 1\nIntroduction\n1.8 Revision history\n"
            "Eye-diagrams shifted to [EPLAN10]\nChapter 8\nWakeup state machine introduced\n"
            "See [EPLAN10] chapter 3 for details.\n",
            "Chapter 8\nElectrical bus driver\n",
        )
        _, references = semantics.analyze_semantics({EPL: epl})
        refs = {ref.raw_text: ref for ref in references[EPL]}
        self.assertEqual(refs["[EPLAN10]"].status, model.ReferenceStatus.UNRESOLVED)
        self.assertEqual(refs["Chapter 8"].target_node_id, f"{EPL}:clause:8")
        self.assertIn("for [EPLAN10]", refs["chapter 3"].reason)

    def test_conformance_panel_keeps_its_letter_and_links_to_the_parent(self):
        analysis = analyze(
            CONFORMANCE, "1 Introduction ........ 2\n",
            "1 Introduction\nSee Figure 17b and Figure 19d.\n"
            "    Figure 17: First stimulus\n    Figure 19: Other stimulus\n",
        )
        _, refs = semantics.analyze_semantics({CONFORMANCE: analysis})
        self.assertEqual([(ref.raw_text, ref.target_node_id) for ref in refs[CONFORMANCE]], [
            ("Figure 17b", f"{CONFORMANCE}:figure:17"), ("Figure 19d", None),
        ])

    def test_numeric_conformance_captions_and_their_references(self):
        analysis = analyze(
            CONFORMANCE,
            "1 Introduction ........ 2\n1.2 Test case ........ 2\n",
            "1 Introduction\n1.2 Test case\n"
            "Figure 1 shows the stimulus. See Table 2 for the expected values.\n"
            "Compare Figure 1-\n2 and Table 2- 3 in the protocol specification.\n"
            "    Figure 1: Stimulus\n    Table 2: Expected values\n",
        )
        _, references = semantics.analyze_semantics({CONFORMANCE: analysis})
        expected = {f"{CONFORMANCE}:figure:1", f"{CONFORMANCE}:table:2"}
        objects = [node for node in analysis.nodes if node.kind in (model.NodeKind.FIGURE, model.NodeKind.TABLE)]
        self.assertEqual({node.node_id for node in objects}, expected)
        self.assertTrue(all(node.parent_id == f"{CONFORMANCE}:clause:1.2" for node in objects))
        resolved = [ref.target_node_id for ref in references[CONFORMANCE] if ref.target_node_id]
        self.assertCountEqual(resolved, expected)

    def test_explicit_lists_keep_each_target_and_share_the_citation(self):
        case = analyze(
            CONFORMANCE,
            "1 Introduction ........ 2\n1.2 Test case ........ 2\n1.3 Local heading ........ 2\n",
            "1 Introduction\n1.2 Test case\n"
            "Refer to Sections 1.2 and 1.3 of the Electrical Physical Layer Specification ([EPL10]).\n"
            "Use tables 1-1, 1-2, and\n1-3 in [EPL10].\n1.3 Local heading\n",
        )
        epl = analyze(
            EPL,
            "Chapter 1 Configuration ........ 2\n1.2 Interface ........ 2\n1.3 Timing ........ 2\n",
            "Chapter 1\nConfiguration\n1.2 Interface\n1.3 Timing\n"
            "    Table 1-1: Levels\n    Table 1-2: Timings\n    Table 1-3: Delays\n",
        )
        _, references = semantics.analyze_semantics({CONFORMANCE: case, EPL: epl})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in references[CONFORMANCE]],
            [
                ("Sections 1.2", f"{EPL}:clause:1.2"), ("1.3", f"{EPL}:clause:1.3"),
                ("tables 1-1", f"{EPL}:table:1-1"), ("1-2", f"{EPL}:table:1-2"), ("1-3", f"{EPL}:table:1-3"),
            ],
        )

    def test_figure_label_wrapped_after_hyphen(self):
        protocol = analyze(
            PROTOCOL,
            "Chapter 9 Host interface ........ 2\n9.1 Introduction ........ 2\n",
            "Chapter 9\nHost interface\n9.1 Introduction\nSee Figures 9-\n1 to 9-3. See Fig. 9-2.\n"
            "    Figure 9-1: Interface architecture\n    Figure 9-2: Context\n    Figure 9-3: Layout\n",
        )
        _, references = semantics.analyze_semantics({PROTOCOL: protocol})
        self.assertEqual(
            [ref.target_node_id for ref in references[PROTOCOL]],
            [f"{PROTOCOL}:figure:{label}" for label in ("9-1", "9-3", "9-2")],
        )
        span = references[PROTOCOL][0].source_span
        self.assertEqual(protocol.text[span.start_offset:span.end_offset], "Figures 9-\n1")

    def test_mixed_objects_share_qualifier_in_their_table_cell(self):
        column = "Asymmetry          RxD           "
        case = analyze(
            CONFORMANCE,
            "1 Introduction ........ 2\n1.6 Test case ........ 2\n",
            "1 Introduction\n1.6 Test case\n"
            f"{column}see Table 6-5 and Figure 6-4 in   -     2 ns\n"
            f"{' ' * len(column)}[EPL10]. Measured at 50%.\n"
            f"{column}see Figure 6-6 in   -     3 ns\n"
            f"{' ' * (len(column) + 10)}[EPL10]. A different column.\n",
        )
        epl = analyze(
            EPL, "Chapter 6 Asymmetric delay ........ 2\n",
            "Chapter 6\nAsymmetric delay\n"
            "    Table 6-5: Asymmetric delay\n    Figure 6-4: Measurement\n    Figure 6-6: Timing\n",
        )
        _, references = semantics.analyze_semantics({CONFORMANCE: case, EPL: epl})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in references[CONFORMANCE]],
            [("Table 6-5", f"{EPL}:table:6-5"), ("Figure 6-4", f"{EPL}:figure:6-4"), ("Figure 6-6", None),
             ("[EPL10]", None)],
        )

    def test_pcts_chi_delay_table_declares_its_clause_reference_column(self):
        column_header = (
            "                  PS3.0.1\n"
            "Parameter         ref.         Earliest visible    Max. delay in CHI               Remarks\n"
        )
        case = analyze(
            CONFORMANCE,
            "1 Introduction ........ 2\n1.10.1 CHI Delay Constraints ........ 2\n",
            "1 Introduction\n1.10.1 CHI Delay Constraints\n"
            f"{column_header}like RUN,    9.3.1.2.1 NA             9.3.2.10",
            f"{column_header}network                    at each update (see 500 µT after each update (see\n"
            "                   9.3.3.4\nmanagement                 [PS10])             [PS10])\n"
            "Table 2: Maximum delay allowed to occur in the CHI\n",
        )
        protocol = analyze(
            PROTOCOL,
            "Chapter 9 CHI ........ 2\n9.3.1.2.1 Commands ........ 2\n9.3.3.4 Network management ........ 2\n",
            "Chapter 9\nCHI\n9.3.1.2.1 Commands\n9.3.3.4 Network management\n",
        )
        _, references = semantics.analyze_semantics({CONFORMANCE: case, PROTOCOL: protocol})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in references[CONFORMANCE]
             if ref.target_kind == model.NodeKind.CLAUSE],
            [("9.3.1.2.1", f"{PROTOCOL}:clause:9.3.1.2.1"), ("9.3.3.4", f"{PROTOCOL}:clause:9.3.3.4")],
        )

    def test_epl_glossary_caption_without_colon(self):
        analysis = analyze(
            EPL,
            "APPENDIX A GLOSSARY ........ 2\n",
            "Appendix A\nGlossary\nTable G-1 lists the terms.\n    Table G-1 Glossary.\n",
        )
        table, = (node for node in analysis.nodes if node.kind == model.NodeKind.TABLE)
        self.assertEqual(table.node_id, f"{EPL}:table:G-1")
        self.assertEqual(table.parent_id, f"{EPL}:clause:A")
        self.assertEqual(table.source_spans[0].pdf_page_start, 2)

    def test_wrapped_named_reference_round_trips_through_the_index(self):
        case = analyze(
            CONFORMANCE,
            "2 Tests ........ 2\n2.1 Test case ........ 2\n",
            "2 Tests\n2.1 Test case\n"
            "Check according to Section\n 9.3.3.2 of the Protocol Specification ([PS10]).\n"
            "See Section 9.3.3.2 of the Electrical Physical Layer Specification ([PS10]).\n",
        )
        protocol = analyze(
            PROTOCOL,
            "Chapter 9 Controller host interface ........ 2\n9.3.3.2 Interrupt service ........ 2\n",
            "Chapter 9\nController host interface\n9.3.3.2 Interrupt service\n",
        )
        documents = (case.document, protocol.document)
        analyses, references = semantics.analyze_semantics({CONFORMANCE: case, PROTOCOL: protocol})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            layout = corpus.CorpusLayout(root)
            manifest = corpus.CorpusManifest(
                generated_at="2026-09-03T12:00:00+00:00",
                extractor=corpus.ExtractionRecord(implementation="test", version="1", arguments=()),
                documents=documents,
            )
            for document in documents:
                path = layout.text(document.document_id)
                path.parent.mkdir(parents=True)
                path.write_text(analyses[document.document_id].text, encoding="utf-8")
            corpus.write_manifest(root, manifest)
            index.build_index(layout, manifest, analyses, references)

            resolved, conflicting = index.references(
                root, kind="clause", label="2.1", document_id=CONFORMANCE,
            )["references"]
            self.assertEqual(resolved["raw_text"], "Section 9.3.3.2")
            self.assertEqual(resolved["target_node_id"], f"{PROTOCOL}:clause:9.3.3.2")
            self.assertEqual(conflicting["status"], "unresolved")
            self.assertIn("title disagrees", conflicting["reason"])

            incoming, = index.referenced_by(
                root, kind="clause", label="9.3.3.2", document_id=PROTOCOL,
            )["references"]
            self.assertEqual(incoming["reference_id"], resolved["reference_id"])

    def test_indefinite_article_is_not_an_appendix_reference(self):
        protocol = analyze(
            PROTOCOL,
            "Chapter 3 Sampling ........ 2\nAppendix A Parameters ........ 3\n",
            "Chapter 3\nSampling\nIn this chapter a glitch is defined. See appendix A.\n",
            "Appendix A\nParameters\n",
        )
        _, refs = semantics.analyze_semantics({PROTOCOL: protocol})
        self.assertEqual(
            [(ref.raw_text, ref.target_node_id) for ref in refs[PROTOCOL]],
            [("appendix A", f"{PROTOCOL}:clause:A")],
        )

    def test_numeric_flexray_clauses_do_not_create_candidates_for_ieee(self):
        ieee = analyze("ieee80211-2016", "", "1. Example\nSee Clause 5.2.\n")
        contents = "Chapter 5 Schedule ........ 2\n5.2 Timing ........ 2\n"
        body = "Chapter 5\nSchedule\n5.2 Timing\nAn unrelated clause.\n"
        _, references = semantics.analyze_semantics({
            ieee.document.document_id: ieee,
            PROTOCOL: analyze(PROTOCOL, contents, body),
            EPL: analyze(EPL, contents, body),
        })
        reference, = references[ieee.document.document_id]
        self.assertEqual(reference.status, model.ReferenceStatus.UNRESOLVED)
        self.assertFalse(reference.candidate_target_ids)

    def test_caption_footnote_requires_coordinate_evidence(self):
        text = "See Figure 2-215 and Figure 3-215.\n\n15 A footnote."
        page_words = mock.Mock(stdout=b"""
            <html xmlns="http://www.w3.org/1999/xhtml"><body>
              <word xMin="10" yMin="10" xMax="24" yMax="19">2-2</word>
              <word xMin="24" yMin="8" xMax="29" yMax="15">15</word>
              <word xMin="50" yMin="10" xMax="64" yMax="19">3-2</word>
              <word xMin="64" yMin="10" xMax="69" yMax="19">15</word>
            </body></html>
        """)
        with mock.patch.object(processor, "run_command", return_value=page_words):
            actual = processor.separate_reference_footnotes(
                Path(f"{PROTOCOL}.pdf"), 2, text, include_caption_labels=True,
            )
        self.assertIn("Figure 2-2 15 and Figure 3-215", actual)

    def test_following_page_caption_footnote_in_partial_extraction(self):
        layout_text = mock.Mock(stdout=b"See Figure 9-2126.\n\fFigure 9-2: Interface.\n\n126 The footnote.\n\f")
        page_words = mock.Mock(stdout=b"""
            <html xmlns="http://www.w3.org/1999/xhtml"><body>
              <word xMin="10" yMin="10" xMax="24" yMax="19">9-2</word>
              <word xMin="24" yMin="8" xMax="29" yMax="15">126</word>
            </body></html>
        """)
        pdf_path = Path(f"{PROTOCOL}.pdf")
        with mock.patch.object(processor, "run_command", side_effect=[layout_text, page_words]) as run:
            pages = processor.extract_pdf_pages(pdf_path, (232,), 341)
        self.assertEqual(pages, [(232, "See Figure 9-2 126.")])
        self.assertEqual(run.call_args_list[0].args[0][-6:], ["-f", "232", "-l", "233", str(pdf_path), "-"])

    def test_caption_footnote_after_wrapped_label(self):
        text = "See Figure 3-\n126. Figure 5-126 is a different label.\n\n26 A footnote."
        page_words = mock.Mock(stdout=b"""
            <html xmlns="http://www.w3.org/1999/xhtml"><body>
              <word>Figure</word><word>3-</word>
              <word xMin="10" yMin="10" xMax="24" yMax="19">1</word>
              <word xMin="24" yMin="8" xMax="29" yMax="15">26</word>
            </body></html>
        """)
        with mock.patch.object(processor, "run_command", return_value=page_words):
            actual = processor.separate_reference_footnotes(
                Path(f"{PROTOCOL}.pdf"), 69, text, include_caption_labels=True,
            )
        self.assertEqual(actual, "See Figure 3-\n1 26. Figure 5-126 is a different label.\n\n26 A footnote.")
