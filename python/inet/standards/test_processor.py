import subprocess
from dataclasses import replace
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    from . import corpus, model, processor
except ImportError:
    import corpus
    import model
    import processor


class StandardsProcessorTest(unittest.TestCase):
    def test_scanned_iso_requires_matching_page_aligned_transcription(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source/iso/isoiec7498-1-1994.pdf"
            sidecar = root / "transcriptions/iso/isoiec7498-1-1994.txt"
            sidecar.parent.mkdir(parents=True)
            with self.assertRaises(FileNotFoundError):
                processor.editions.iso_7498_pages(source)
            sidecar.write_text("\f" * 22 + "5.8.1.9 segmenting: Example\n\n"
                               "5.8.1.10 reassembling: Other text" + "\f" * 46)
            with mock.patch.object(processor.editions, "ISO_7498_OCR_SHA256", corpus.sha256_file(sidecar)):
                pages = processor.editions.iso_7498_pages(source, (6, 23))
                self.assertEqual(pages[0], (6, ""))
                labels = processor.editions.heading_lines(processor.editions.ISO_7498, pages)
                self.assertEqual(labels, {(23, 1): ("5.8.1.9", "segmenting")})
                sidecar.write_text("changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    processor.editions.iso_7498_pages(source)

    def test_historical_bridge_terms_are_edition_specific(self):
        pages = [(87, "3.184 Priority-tagged frame: Example\n3.185 Protection Segment: Other")]
        self.assertEqual(processor.editions.bookmark_lines("ieee8021q-2018", pages, ()),
                         {(87, 1): ("3.184", "Priority-tagged frame")})
        self.assertFalse(processor.editions.bookmark_lines("ieee8021q-2022", pages, ()))

    def test_archive_requires_complete_local_coverage_and_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source" / "ietf" / "rfc7252.txt"
            source.parent.mkdir(parents=True)
            source.write_text("Cover\n\f1.  Introduction\nBody\nAppendix A.  Example\n")
            output = root / "processed" / "ietf"
            entry = processor.editions.EDITIONS[source.name]
            with mock.patch.dict(processor.editions.EDITIONS, {
                source.name: (*entry[:3], corpus.sha256_file(source)),
            }):
                self.assertEqual(processor.discover_pdfs(root), [source])
                with self.assertRaisesRegex(ValueError, "single index"):
                    processor.build(output.parent, source.parent)
                processor.build(output, source.parent)
                self.assertEqual(processor.check_archive(root), 1)
                self.assertEqual(processor.get(output, kind="clause", label="1")["page_start"], 2)
                self.assertEqual(processor.get(output, kind="clause", label="A")["title"], "Example")
                self.assertEqual(processor.search(output, "Cover")[0]["node_id"], "rfc7252:page:1")
                extra = source.with_name("unregistered.txt")
                extra.touch()
                with self.assertRaisesRegex(ValueError, "missing full index"):
                    processor.check_archive(root)
                extra.unlink()
                source.write_text("Changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    processor.check_archive(root)

    def test_html_headings_and_inline_content_exclude_scripts_and_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "sample.html"
            source.write_text("<nav>Menu</nav><script>hidden</script><h2><span>3.1</span>. "
                              "Setup</h2><p>First &amp; <b>second</b></p>")
            pages, headings = processor.editions.html_text(source)
            self.assertEqual(pages, [(1, "3.1. Setup\nFirst & second")])
            self.assertEqual(headings, {(1, 1): ("3.1", "Setup")})

    def test_bookmarks_disambiguate_numbered_program_lines_and_headings(self):
        pages = [(1, "3.1   Wrong page"), (2, "3.1  SET X\n3.1     Setup\n61     ENDIF")]
        labels = processor.editions.bookmark_lines("etsi-example", pages, [(2, "3.1 Setup")])
        self.assertEqual(labels, {(2, 2): ("3.1", "Setup")})

    def test_amendments_identify_their_base_editions(self):
        for suffix, base in (("ax-2021", "2020"), ("ba-2021", "2020"), ("e-2005", "1999")):
            profile = processor.profile_for_pdf(f"80211{suffix}.pdf")
            self.assertEqual(profile.amends, ("ieee80211-" + base,))

    def test_2016_discovery_preserves_separate_base_editions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (
                "80211-2016.pdf",
                "80211ax-2024.pdf",
                "80211be-2024.pdf",
                "80211-2020.pdf",
                "supporting.pdf",
            ):
                (root / name).touch()
            self.assertEqual(
                {"80211-2016.pdf", "80211-2020.pdf", "80211ax-2024.pdf", "80211be-2024.pdf"},
                {path.name for path in processor.discover_pdfs(root)},
            )
            canonical = root / "80211-2024.pdf"
            canonical.touch()
            self.assertEqual(
                {"80211-2016.pdf", "80211-2020.pdf", "80211-2024.pdf", "80211be-2024.pdf"},
                {path.name for path in processor.discover_pdfs(root)},
            )
            self.assertEqual(
                processor.profile_for_pdf(root / "80211ax-2024.pdf"),
                processor.profile_for_pdf(canonical),
            )
        profile = processor.profile_for_pdf(Path("80211-2016.pdf"))
        self.assertEqual("ieee80211-2016", profile.document_id)
        self.assertEqual("IEEE Std 802.11-2016", profile.title)
        self.assertEqual("2016", profile.revision)
        self.assertEqual(model.DocumentKind.BASE_STANDARD, profile.kind)
        self.assertEqual((), profile.amends)
        amendment = processor.profile_for_pdf(Path("80211be-2024.pdf"))
        self.assertEqual(("ieee80211-2024",), amendment.amends)

    def test_802154_discovery_keeps_supporting_pdfs_out(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("802154-2024.pdf", "80211ax-2024.pdf", "supporting.pdf"):
                (root / name).touch()
            self.assertEqual(
                {"802154-2024.pdf", "80211ax-2024.pdf"},
                {path.name for path in processor.discover_pdfs(root)},
            )
        profile = processor.profile_for_pdf(Path("802154-2024.pdf"))
        self.assertEqual("ieee802154-2024", profile.document_id)
        self.assertEqual("IEEE Std 802.15.4-2024", profile.title)
        self.assertEqual(model.DocumentKind.BASE_STANDARD, profile.kind)
        self.assertEqual((), profile.amends)

    def test_8021dg_annex_navigation_distinguishes_external_references(self):
        pages = [
            (1, "Contents\nAnnex F (informative) Example ............... 3\n"),
            (2, "1. Overview\nSee Annex F, [Q] Annex F and Annex F of [Q].\n"),
            (3, "Annex F (informative) Example\n(informative)\n\nExample11\n\nF.1 Details\n"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "8021DG-2025.pdf").touch()
            output = root / "processed"
            with (
                mock.patch.object(processor, "pdfinfo", return_value={"Pages": "3"}),
                mock.patch.object(processor, "tool_version", return_value="test"),
                mock.patch.object(processor, "extract_pdf_pages", return_value=pages),
            ):
                processor.build(output_dir=output, standards_dir=root)
            annex_id = "ieee8021dg-2025:clause:F"
            annex = processor.get(output, node_id=annex_id)
            self.assertEqual((3, "Example"), (annex["page_start"], annex["title"]))
            child = processor.get(output, node_id=annex_id + ".1")
            self.assertEqual(annex_id, child["parent_id"])
            refs = processor.refs(output, node_id="ieee8021dg-2025:clause:1")
            self.assertEqual(
                [annex_id, None, None],
                [ref["target_node_id"] for ref in refs["references"]],
            )

    def test_automotive_amendments_and_corrigenda_have_separate_identities(self):
        for base, amendment, correction in (
            ("ieee8021as-2020", "8021ASdn-2024.pdf", "8021AS-2020_Cor1-2021.pdf"),
            ("ieee8021cb-2017", "8021CBdb-2021.pdf", "8021CB-2017-Cor1-2026.pdf"),
        ):
            for name, kind in ((amendment, model.DocumentKind.AMENDMENT),
                               (correction, model.DocumentKind.CORRIGENDUM)):
                profile = processor.profile_for_pdf(name)
                self.assertEqual((kind, (base,)), (profile.kind, profile.amends))
                self.assertNotEqual(base, profile.document_id)

    def test_automotive_clause_anchors(self):
        cases = [
            ("8021CBdb-2021.pdf", "  12.3.1a Example\n", None, "12.3.1a"),
            ("ts_103324v020101p.pdf", " Annex F (normative):\n Example\n", None, "F"),
            ("AUTOSAR_FO_PRS_E2EProtocol-R24-11.pdf",
             "          AUTOSAR FO R24-11\nA   Example\nA.1  Detail\n",
             [(1, "A Example"), (1, "A.1 Detail")], "A"),
        ]
        for name, text, outline, label in cases:
            with self.subTest(name=name):
                profile = processor.profile_for_pdf(name)
                document = model.StandardDocument(
                    profile.document_id, profile.title, profile.revision, profile.kind,
                    name, "a" * 64, 1, amends=profile.amends,
                )
                analysis = processor.analyze_structure(document, [(1, text)], outline=outline)
                first = analysis.nodes[0]
                self.assertEqual((label, "Example"), (first.label, first.title))
                if outline:
                    self.assertEqual(first.node_id, analysis.nodes[1].parent_id)

    def test_bridge_layout_preserves_lowercase_fields_and_one_printed_caption(self):
        profile = processor.profile_for_pdf("8021Q-2022.pdf")
        document = model.StandardDocument(
            profile.document_id, profile.title, profile.revision, profile.kind, "bridge.pdf", "a" * 64, 1,
        )
        text = (
            "1. Example\n\n          1.1 variableName\n\n"
            "          1.2 and 1.3 are referenced on the next line.\n"
            "          1.3 in this paragraph continues a reference.\n"
            "                    Figure 1-1—Partial\nDiagram\n"
            "                    Figure 1-1—Complete caption\n"
        )
        analysis = processor.analyze_structure(document, [(1, text)])
        nodes = {node.label: node for node in analysis.nodes}
        self.assertEqual("variableName", nodes["1.1"].title)
        self.assertNotIn("1.2", nodes)
        self.assertNotIn("1.3", nodes)
        self.assertEqual("Complete caption", nodes["1-1"].title)
        self.assertEqual(2, len(nodes["1-1"].source_spans))

    def test_mib_page_recovers_cid_text_only_when_the_header_is_encoded(self):
        plain = "IEEE Std 802.1Q-2022\n17.7 MIB modules"
        encoded = "".join(chr(ord(c) - 29) if c != "\n" else c for c in plain)
        self.assertEqual(plain, processor._bridge_mib_page(encoded))
        self.assertEqual(plain, processor._bridge_mib_page(plain))

    def test_asn_module_preserves_assignment_comments_and_rejects_changed_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "SREM-PDU-Descriptions-v2.3.1.asn"
            path.write_text(
                "SREM-PDU-Descriptions { 1 }\nDEFINITIONS AUTOMATIC TAGS ::= BEGIN\n"
                "One ::= INTEGER\n/**\n * Second\n   wrapped line\n */\nTwo\t::= BOOLEAN\nEND\n"
            )
            module, version, _, _ = processor.ASN_MODULES[path.name]
            record = (module, version, 3, corpus.sha256_file(path))
            output = root / "index"
            with mock.patch.dict(processor.ASN_MODULES, {path.name: record}):
                processor.build(output_dir=output, standards_dir=root)
                self.assertNotIn("Second", processor.define(output, term="One")["text"])
                self.assertIn("wrapped line", processor.define(output, term="Two")["text"])
                self.assertEqual("fresh", processor.status(output, root)["documents"][0]["state"])
                path.write_text("changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    processor.build(output_dir=output, standards_dir=root)

    def test_page_spec_is_sorted_unique_and_rejects_empty_components(self):
        self.assertEqual((1, 2, 4), processor.parse_page_spec("4,1-2,2"))
        with self.assertRaisesRegex(ValueError, "empty component"):
            processor.parse_page_spec("1,,2")

    def test_document_profiles_separate_base_and_amendment_identities(self):
        base = processor.profile_for_pdf(Path("80211ax-2024.pdf"))
        amendment = processor.profile_for_pdf(Path("80211be-2024.pdf"))
        self.assertEqual("ieee80211-2024", base.document_id)
        self.assertEqual(model.DocumentKind.BASE_STANDARD, base.kind)
        self.assertEqual((base.document_id,), amendment.amends)
        with self.assertRaisesRegex(ValueError, "no reviewed document profile"):
            processor.profile_for_pdf(Path("supporting.pdf"))

    def test_extraction_preserves_requested_physical_page_numbers(self):
        completed = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b"first\fsecond\f", stderr=b""
        )
        with mock.patch.object(processor, "run_command", return_value=completed):
            pages = processor.extract_pdf_pages(
                Path("80211ax-2024.pdf"), (7, 8), 10
            )
        self.assertEqual([(7, "first"), (8, "second")], pages)

    def test_raised_footnote_is_separate_from_the_clause_number(self):
        text = "See 10.4.31\n\n31\nA synthetic footnote.\n"
        xml = (
            '<html xmlns="http://www.w3.org/1999/xhtml"><word '
            'xMin="90" xMax="110" yMin="105" yMax="117">10.4.</word>'
            '<word xMin="110" xMax="118" yMin="103" yMax="112">31</word></html>'
        )
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout=xml.encode(), stderr=b"")
        with mock.patch.object(processor, "run_command", return_value=completed):
            actual = processor.separate_reference_footnotes(Path("example.pdf"), 7, text)
        self.assertEqual("See 10.4. 31\n\n31\nA synthetic footnote.\n", actual)

    def test_baseline_digits_do_not_change_a_clause_number(self):
        text = "See 10.4.31\n\n31 A synthetic footnote.\n"
        xml = (
            '<html xmlns="http://www.w3.org/1999/xhtml"><word '
            'xMin="90" xMax="110" yMin="105" yMax="117">10.4.</word>'
            '<word xMin="110" xMax="118" yMin="105" yMax="117">31</word></html>'
        )
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout=xml.encode(), stderr=b"")
        with mock.patch.object(processor, "run_command", return_value=completed):
            actual = processor.separate_reference_footnotes(Path("example.pdf"), 7, text)
        self.assertEqual(text, actual)

    def test_repeated_joined_text_requires_unambiguous_position_evidence(self):
        text = "See 10.4.31 twice: 10.4.31\n\n31 A synthetic footnote.\n"
        xml = (
            '<html xmlns="http://www.w3.org/1999/xhtml"><word '
            'xMin="90" xMax="110" yMin="105" yMax="117">10.4.</word>'
            '<word xMin="110" xMax="118" yMin="103" yMax="112">31</word></html>'
        )
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout=xml.encode(), stderr=b"")
        with mock.patch.object(processor, "run_command", return_value=completed):
            actual = processor.separate_reference_footnotes(Path("example.pdf"), 7, text)
        self.assertEqual(text, actual)

    def test_build_publishes_complete_structural_corpus(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf = root / "80211ax-2024.pdf"
            pdf.write_bytes(b"test pdf")
            output = root / "processed"
            document = model.StandardDocument(
                document_id="ieee80211-2024",
                title="IEEE Std 802.11-2024",
                revision="2024",
                kind=model.DocumentKind.BASE_STANDARD,
                source_path=str(pdf),
                source_sha256="a" * 64,
                pdf_page_count=1,
            )
            extractor = corpus.ExtractionRecord(
                implementation="test", version="1", arguments=()
            )
            page_text = "10. Medium access control\n10.1 Block Ack\nSetup text.\n"
            with (
                mock.patch.object(processor, "expected_document", return_value=document),
                mock.patch.object(processor, "extraction_record", return_value=extractor),
                mock.patch.object(
                    processor, "extract_pdf_pages", return_value=[(1, page_text)]
                ),
            ):
                result = processor.build(output_dir=output, pdfs=[str(pdf)])

            layout = corpus.CorpusLayout(output)
            self.assertEqual("built", result["status"])
            self.assertTrue(layout.nodes(document.document_id).is_file())
            self.assertTrue(layout.occurrences(document.document_id).is_file())
            self.assertTrue(layout.diagnostics(document.document_id).is_file())
            self.assertTrue(layout.references(document.document_id).is_file())
            self.assertTrue(layout.index.is_file())
            self.assertTrue(layout.manifest.is_file())

    def test_partial_build_requires_one_document(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            processor.build(
                pdfs=["80211ax-2024.pdf", "80211be-2024.pdf"],
                page_spec="1-2",
            )

    def test_status_reports_malformed_corpus_as_incompatible(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "processed"
            output.mkdir()
            (output / corpus.MANIFEST_FILENAME).write_text(
                '{"format": "inet-standards-corpus", "format_version": 2}\n',
                encoding="utf-8",
            )
            result = processor.status(
                output_dir=output, standards_dir=Path(directory) / "standards"
            )
        self.assertEqual("incompatible", result["corpus_state"])
        self.assertIn("rebuild", result["corpus_error"])

    def test_status_reports_extractor_staleness_separately_from_source_hash(self):
        document = model.StandardDocument(
            document_id="ieee80211-2024",
            title="IEEE Std 802.11-2024",
            revision="2024",
            kind=model.DocumentKind.BASE_STANDARD,
            source_path="base.pdf",
            source_sha256="a" * 64,
            pdf_page_count=1,
        )
        recorded_extractor = corpus.ExtractionRecord(
            implementation="test", version="recorded", arguments=()
        )
        current_extractor = corpus.ExtractionRecord(
            implementation="test", version="runtime", arguments=()
        )
        manifest = corpus.CorpusManifest(
            generated_at="2026-09-03T12:00:00+00:00",
            extractor=recorded_extractor,
            documents=(document,),
        )
        with (
            mock.patch.object(
                processor,
                "discover_pdfs",
                return_value=[Path("80211ax-2024.pdf")],
            ),
            mock.patch.object(processor, "expected_document", return_value=document),
            mock.patch.object(processor, "extraction_record", return_value=current_extractor),
            mock.patch.object(processor.corpus, "validate_complete_corpus", return_value=manifest),
            mock.patch.object(processor.structural_index, "document_counts", return_value={}),
        ):
            result = processor.status()
        self.assertEqual("ready", result["corpus_state"])
        self.assertEqual("stale", result["extractor_state"])
        self.assertEqual("stale", result["documents"][0]["state"])

    def test_status_uses_recorded_selection_for_matching_source(self):
        source = model.StandardDocument(
            document_id="anep-87-a-v2", title="ANEP-87", revision="Edition A Version 2",
            kind=model.DocumentKind.BASE_STANDARD, source_path="janus.pdf",
            source_sha256="a" * 64, pdf_page_count=108,
        )
        selection = (17, 19, 22, 27, 28, 35, 37, 38)
        extractor = corpus.ExtractionRecord("test", "1", ())
        manifest = corpus.CorpusManifest(
            "2026-09-03T12:00:00+00:00", extractor, (replace(source, extracted_pdf_pages=selection),),
        )
        with (
            mock.patch.object(processor, "expected_document", return_value=source) as expected,
            mock.patch.object(processor, "extraction_record", return_value=extractor),
            mock.patch.object(corpus, "validate_complete_corpus", return_value=manifest),
            mock.patch.object(processor.structural_index, "document_counts", return_value={}),
        ):
            row = processor.status(pdfs=["janus.pdf"])["documents"][0]
            self.assertEqual(row["state"], "partial")
            self.assertEqual(row["extracted_pdf_pages"], list(selection))
            expected.return_value = replace(source, source_sha256="b" * 64)
            row = processor.status(pdfs=["janus.pdf"])["documents"][0]
            self.assertEqual(row["state"], "stale")
            self.assertIsNone(row["extracted_pdf_pages"])


if __name__ == "__main__":
    unittest.main()
