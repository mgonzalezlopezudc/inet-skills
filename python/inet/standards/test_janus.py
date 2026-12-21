import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from . import corpus, model, processor, semantics, structure


PDF = "ANEP-87 EDA V2 E.pdf"
DOCUMENT = "anep-87-a-v2"


class JanusStandardsTest(unittest.TestCase):
    def test_rejects_truncated_and_padded_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PDF
            path.touch()
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "1"}):
                with self.assertRaisesRegex(ValueError, "expected 108 PDF pages"):
                    processor.expected_document(path, (1,))
            bodies = ["body"] * 108
            for number, heading in processor.JANUS_HEADINGS.items():
                bodies[number - 1] = heading + " Title"
            for number in (13, 36, 107):
                with self.subTest(page=number), mock.patch.object(processor, "run_command") as run:
                    damaged = bodies.copy()
                    damaged[number - 1] = "INTENTIONALLY BLANK"
                    run.return_value.stdout = ("\f".join(damaged) + "\f").encode()
                    with self.assertRaisesRegex(ValueError, f"PDF page {number}$"):
                        processor.extract_pdf_pages(path, None, 108)

    def test_blank_leaves_and_back_cover_cannot_supply_targets(self):
        pages = [
            (17, "2.1.1 Fields\nSee Annex B and Annex E."),
            (35, "ANNEX B Reservation\n0 0,32"),
            (38, "INTENTIONALLY BLANK"),
            (107, "ANNEX E Versions"),
            (108, "ANEP-87 (A)(2)"),
        ]
        document = model.StandardDocument(
            document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
            pdf_page_count=108, extracted_pdf_pages=(17, 38, 108),
        )
        analysis = structure.select_janus_pages(document, pages)
        self.assertIn("INTENTIONALLY BLANK", analysis.text)
        self.assertEqual([node.label for node in analysis.nodes], ["2.1.1"])
        _, refs = semantics.analyze_semantics({DOCUMENT: analysis})
        self.assertEqual([ref.target_label for ref in refs[DOCUMENT]], ["B", "E"])
        self.assertTrue(all(ref.status == model.ReferenceStatus.UNRESOLVED for ref in refs[DOCUMENT]))

    def test_paragraph_citations_require_all_target_pages(self):
        pages = [
            (19, "2.1.5 Tones\nSee subsection 2.1.7.2."),
            (22, "2.1.7 Timing\n2. Chip duration"),
            (23, "continues here.\n3. Multiplier."),
            (27, "2.2.2 Backoff\nBusy (see 2.2.3-2)."),
            (28, "2.2.3 Telephone\n2. Guard time."),
            (35, "ANNEX B Reservation\nAs defined in 2.1.7.3."),
        ]
        for timing_pages, expected in [
            ((22,), (False, False)), ((23,), (False, True)), ((22, 23), (True, True)),
        ]:
            with self.subTest(timing_pages=timing_pages):
                document = model.StandardDocument(
                    document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
                    kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
                    pdf_page_count=108, extracted_pdf_pages=(19, *timing_pages, 27, 28, 35),
                )
                analysis = structure.select_janus_pages(document, pages)
                _, refs = semantics.analyze_semantics({DOCUMENT: analysis})
                first, guard, last = refs[DOCUMENT]
                self.assertEqual((bool(first.target_node_id), bool(last.target_node_id)), expected)
                self.assertEqual(guard.target_node_id, f"{DOCUMENT}:clause:2.2.3")
                self.assertEqual(guard.raw_text, "2.2.3-2")
                span = guard.source_span
                self.assertEqual(analysis.text[span.start_offset:span.end_offset], guard.raw_text)

    def test_separates_only_reviewed_footnote_anchors(self):
        examples = [
            (17, "Version 41\nAnnexes B & C2", "Version 4 [1]\nAnnexes B & C [2]"),
            (32, "Annex A to\nANEP-87\n209 Macedonia3", "209 Macedonia [3]"),
            (37, "1274  632,64", "127 [4]  632,64"),
            (107, "number5", "number [5]"),
            (36, "1274  632,64", "1274  632,64"),
        ]
        for page, source, expected in examples:
            with self.subTest(page=page):
                self.assertEqual(processor._janus_page(page, source), expected)

    def test_packet_notes_and_references_keep_their_source_pages(self):
        pages = [
            (16, "2.1.1 Baseline packet"),
            (17, "Annexes B & C [2]\nTable I: Fields\n\n2.1.2 CRC\nSee Table I.\n\n"
                 "1 In case of a JANUS baseline packet see ANNEX E.\n2 See ANNEX B."),
            (20, "2.1.6 Hopping\nSee references in Chapter 3."),
            (29, "CHAPTER 3 References"),
            (35, "ANNEX B Reservation"),
            (39, "ANNEX C Repeat"),
            (107, "ANNEX E Versions"),
        ]
        document = model.StandardDocument(
            document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
            pdf_page_count=108, extracted_pdf_pages=tuple(number for number, _ in pages),
        )
        analyses, refs = semantics.analyze_semantics({DOCUMENT: structure.analyze_structure(document, pages)})
        links = [(ref.source_node_id.split(":")[-1], ref.target_label, ref.source_span.pdf_page_start)
                 for ref in refs[DOCUMENT]]
        self.assertEqual(links, [
            ("2.1.1", "B", 17), ("2.1.1", "C", 17), ("2.1.2", "I", 17),
            ("2.1.1", "E", 17), ("2.1.1", "B", 17), ("2.1.6", "3", 20),
        ])
        self.assertTrue(all(ref.target_node_id for ref in refs[DOCUMENT]))
        analysis = analyses[DOCUMENT]
        crc = next(node for node in analysis.nodes if node.label == "2.1.2")
        self.assertNotIn("ANNEX", "".join(analysis.text[s.start_offset:s.end_offset] for s in crc.source_spans))

    def test_partial_selection_preserves_owners_and_excludes_gaps(self):
        pages = [
            (31, "ANNEX A Classes"),
            (32, "ANNEX A Classes (contd.)\n127 OPEN"),
            (33, "ANNEX A Classes (contd.)\n240 Latvia"),
            (35, "ANNEX B Reservation\n0 0,32"),
            (36, "28 6,72"),
            (37, "127 [4] 632,64"),
            (39, "ANNEX C Repeat\n0 3"),
            (40, "127 20736000"),
        ]
        for selection, labels in [((36,), ["B"]), ((32, 33), ["A"]), ((32, 33, 35, 37, 40), ["A", "B", "C"])]:
            with self.subTest(selection=selection):
                document = model.StandardDocument(
                    document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
                    kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
                    pdf_page_count=108, extracted_pdf_pages=selection,
                )
                analysis = structure.select_janus_pages(document, pages)
                self.assertEqual([node.label for node in analysis.nodes], labels)
                self.assertEqual(analysis.text, "\f".join(dict(pages)[number] for number in selection))
                spans = [span for node in analysis.nodes for span in node.source_spans]
                self.assertEqual([(s.pdf_page_start, s.pdf_page_end) for s in spans], [(p, p) for p in selection])
                for span in spans:
                    self.assertEqual(analysis.text[span.start_offset:span.end_offset], dict(pages)[span.pdf_page_start])

    def test_requires_the_reviewed_edition(self):
        cover = (
            "NATO STANDARD\nANEP-87\nDIGITAL UNDERWATER SIGNALLING STANDARD\n"
            "FOR NETWORK NODE DISCOVERY & INTEROPERABILITY\nEdition A Version 2\nFEBRUARY 2024"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PDF
            path.touch()
            self.assertEqual(processor.discover_pdfs(path.parent), [path])
            with mock.patch.object(processor, "pdfinfo", return_value={"Pages": "108"}), \
                 mock.patch.object(processor, "extract_pdf_pages") as extract:
                extract.return_value = [(1, cover.replace("Version 2", "Version 1"))]
                with self.assertRaisesRegex(ValueError, "PDF cover does not match"):
                    processor.expected_document(path, None)
                extract.return_value = [(1, cover)]
                # The cover and page count also match a copy with page 37
                # substituted for page 36. Require the reviewed source bytes.
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    processor.expected_document(path, None)
                with mock.patch.object(processor, "JANUS_SOURCE_SHA256", corpus.sha256_file(path)):
                    document = processor.expected_document(path, None)
                self.assertEqual((document.document_id, document.revision), (DOCUMENT, "Edition A Version 2"))

    def test_build_repairs_damaged_artifacts_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / PDF
            path.write_bytes(b"fixture")
            output = root / "index"
            layout = corpus.CorpusLayout(output)
            args = dict(output_dir=output, pdfs=[str(path)])
            document = model.StandardDocument(
                document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
                kind=model.DocumentKind.BASE_STANDARD, source_path=str(path),
                source_sha256=corpus.sha256_file(path), pdf_page_count=108,
            )
            pages = [(i, "ANNEX B Reservation\n0 0,32" if i == 35 else "") for i in range(1, 109)]
            with (
                mock.patch.object(processor, "expected_document", return_value=document),
                mock.patch.object(processor, "extraction_record", return_value=corpus.ExtractionRecord("test", "1", ())),
                mock.patch.object(processor, "extract_pdf_pages", return_value=pages),
            ):
                self.assertEqual(processor.build(**args)["status"], "built")
                self.assertEqual(processor.build(**args)["status"], "fresh")
                damaged = [
                    layout.text(DOCUMENT), layout.page(DOCUMENT, 35), layout.nodes(DOCUMENT),
                    layout.occurrences(DOCUMENT), layout.references(DOCUMENT),
                    layout.diagnostics(DOCUMENT), layout.index,
                ]
                for artifact in damaged:
                    with self.subTest(file=artifact.name):
                        original = artifact.read_bytes()
                        artifact.write_bytes(b"" if artifact == layout.text(DOCUMENT) else b"!" + original[1:])
                        status = processor.status(**args)
                        self.assertEqual(status["corpus_state"], "incompatible")
                        self.assertIn(artifact.name, status["corpus_error"])
                        with self.assertRaisesRegex(corpus.IncompatibleCorpusError, "checksum mismatch"):
                            processor.lint(output)
                        self.assertEqual(processor.build(**args)["status"], "built")
                        self.assertEqual(artifact.read_bytes(), original)
                        self.assertEqual(processor.status(**args)["documents"][0]["state"], "fresh")
                manifest = corpus.load_manifest(output)
                corpus.write_manifest(output, corpus.CorpusManifest(
                    manifest.generated_at, manifest.extractor, manifest.documents,
                ))
                self.assertEqual(processor.status(**args)["corpus_state"], "incompatible")
                with self.assertRaisesRegex(corpus.IncompatibleCorpusError, "missing JANUS artifact checksums"):
                    processor.search(output, "Reservation")
                self.assertEqual(processor.build(**args)["status"], "built")

    def test_queries_reject_changed_sqlite_metadata_even_when_source_spans_match(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "index"
            layout = corpus.CorpusLayout(root)
            document = model.StandardDocument(
                document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
                kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
                pdf_page_count=108, extracted_pdf_pages=(35,),
            )
            pages = [(35, "ANNEX B Reservation Interval table\n0 0,32")]
            with (
                mock.patch.object(processor, "expected_document", return_value=document),
                mock.patch.object(processor, "extraction_record", return_value=corpus.ExtractionRecord("test", "1", ())),
                mock.patch.object(processor, "extract_pdf_pages", return_value=pages),
            ):
                processor.build(output_dir=root, pdfs=[PDF], page_spec="35")
            lookup = dict(kind="clause", label="B", document_id=DOCUMENT)
            self.assertEqual(processor.get(root, **lookup)["title"], "Reservation Interval table")
            with closing(sqlite3.connect(layout.index)) as db:
                db.execute("UPDATE nodes SET title = 'Wrong label' WHERE label = 'B'")
                db.commit()
            for query, options in [
                (processor.get, lookup), (processor.get, {"source_span": DOCUMENT + "@0:5"}),
                (processor.search, {"query": "Reservation"}), (processor.lint, {}),
                (processor.refs, lookup), (processor.referenced_by, lookup),
                (processor.define, {"term": "Reservation"}),
            ]:
                with self.subTest(query=query.__name__, options=options):
                    with self.assertRaisesRegex(corpus.IncompatibleCorpusError, "checksum mismatch for index.sqlite"):
                        query(root, **options)

    def test_caption_ownership_continuations_and_paragraph_citations(self):
        pages = [
            (11, "CHAPTER 2 Technical Specification .... 2-1\nANNEX A Classes .... A-1"),
            (15, "CHAPTER 2 Technical Specification\n2.1 Physical layer\n2.1.5 Wake-up\n"
                 "See subsection 2.1.7.2 and Fig. I.\nFigure I: Diagram\n\nText after figure."),
            (22, "2.1.7 Timing\n2. Timing details."),
            (23, "More details.\nTable II. This is prose."),
            (31, "ANNEX A Classes\nClass listing"),
            (32, "ANNEX A Classes (contd.)\nMore classes"),
            (41, "ANNEX D Applications"),
            (64, "002 Underwater AIS\n002 – 08 AIS\nData row\nTable XXI: Message\n"
                 "   fields\n\nFollowing text.\nSee Table XXI and Annex A."),
        ]
        document = model.StandardDocument(
            document_id=DOCUMENT, title="ANEP-87", revision="Edition A Version 2",
            kind=model.DocumentKind.BASE_STANDARD, source_path=PDF, source_sha256="a" * 64,
            pdf_page_count=108, extracted_pdf_pages=tuple(number for number, _ in pages),
        )
        analyses, references = semantics.analyze_semantics({DOCUMENT: structure.analyze_structure(document, pages)})
        analysis = analyses[DOCUMENT]
        nodes = {node.node_id: node for node in analysis.nodes}
        self.assertEqual(len(nodes[f"{DOCUMENT}:clause:A"].source_spans), 2)
        self.assertNotIn(f"{DOCUMENT}:table:II", nodes)
        table = nodes[f"{DOCUMENT}:table:XXI"]
        self.assertEqual(table.parent_id, f"{DOCUMENT}:clause:D.002.08")
        self.assertEqual(table.title, "Message fields")
        span, = table.source_spans
        self.assertEqual(analysis.text[span.start_offset:span.end_offset], "Table XXI: Message\n   fields")
        parent = nodes[table.parent_id]
        body = " ".join(analysis.text[s.start_offset:s.end_offset] for s in parent.source_spans)
        self.assertIn("Data row", body)
        self.assertIn("Following text.", body)
        resolved = {ref.raw_text: ref.target_node_id for ref in references[DOCUMENT]}
        self.assertEqual(resolved["subsection 2.1.7.2"], f"{DOCUMENT}:clause:2.1.7")
        self.assertEqual(resolved["Fig. I"], f"{DOCUMENT}:figure:I")
        self.assertEqual(resolved["Table XXI"], table.node_id)
        self.assertEqual(resolved["Annex A"], f"{DOCUMENT}:clause:A")
