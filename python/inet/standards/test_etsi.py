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


ACCESS = "etsi-en-303797-v2.1.1"
GEONET = "etsi-ts-103836-4-2-v2.1.1"


def analyze(document_id, *pages):
    document = model.StandardDocument(
        document_id=document_id,
        title=document_id,
        revision=document_id.rsplit("-v", 1)[1],
        kind=model.DocumentKind.BASE_STANDARD,
        source_path=f"{document_id}.pdf",
        source_sha256="a" * 64,
        pdf_page_count=len(pages),
    )
    return structure.analyze_structure(document, enumerate(pages, 1))


class EtsiStandardsTest(unittest.TestCase):
    def test_pilot_pdfs_have_edition_specific_profiles(self):
        filenames = ("en_303797v020101p.pdf", "ts_1038360402v020101p.pdf")
        for filename, document_id in zip(filenames, (ACCESS, GEONET)):
            self.assertEqual(processor.profile_for_pdf(filename).document_id, document_id)

    def test_pdf_metadata_catches_a_mislabeled_edition(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "en_303797v020101p.pdf"
            path.touch()
            information = {"Pages": "23", "Subject": "EN 303 797 - V2.0.0"}
            with mock.patch.object(processor, "pdfinfo", return_value=information):
                with self.assertRaisesRegex(ValueError, "does not match ETSI EN 303 797 V2.1.1"):
                    processor.expected_document(path, None)

    def test_headings_and_locators_preserve_clause_text_and_pages(self):
        analysis = analyze(
            ACCESS,
            "Contents\n4           Example ..............................................2\n",
            "4           Access\n4.1         Limits\n"
            "Compute the constraint.                                             (7)\n"
            "Use Equation 7 to choose a limit.\n"
            "                 Table 4: Mapping of values over\n"
            "                          two lines\n"
            "4           Field               1         Example row\n"
            "0                   1                  2                 3\n"
            "Annex A (normative):\nModel values\n"
            "                 Table A.1: Model constants\n",
        )
        nodes = {(node.kind.value, node.label): node for node in analysis.nodes}
        self.assertEqual(nodes["clause", "4"].title, "Access")
        self.assertNotIn(("clause", "0"), nodes)
        self.assertEqual(nodes["table", "4"].title, "Mapping of values over two lines")
        self.assertEqual(nodes["table", "A.1"].parent_id, f"{ACCESS}:clause:A")
        self.assertEqual(nodes["clause", "A"].title, "Model values")
        equation = nodes["equation", "7"]
        self.assertEqual(equation.parent_id, f"{ACCESS}:clause:4.1")
        self.assertEqual(equation.source_spans[0].pdf_page_start, 2)
        section = nodes["clause", "4.1"].source_spans[0]
        self.assertIn("Use Equation 7", analysis.text[section.start_offset:section.end_offset])

    def test_outline_targets_do_not_infer_outgoing_edges_or_choose_a_release(self):
        source = analyze(GEONET, "4           Access\nSee ETSI TS 103 836-4-1, clause 6.\n")
        targets = [
            analyze(f"etsi-ts-103836-4-1-v{version}", "6           Address\nSee clause 6.\n")
            for version in ("2.1.1", "2.2.1")
        ]
        _, refs = semantics.analyze_semantics({GEONET: source}, target_only=targets)
        self.assertEqual(set(refs), {GEONET})
        ref, = refs[GEONET]
        self.assertEqual(ref.status.value, "ambiguous")
        self.assertIsNone(ref.target_node_id)
        self.assertEqual(ref.candidate_target_ids, tuple(
            f"{target.document.document_id}:clause:6" for target in targets
        ))

        _, single = semantics.analyze_semantics({GEONET: source}, target_only=targets[:1])
        candidate, = single[GEONET]
        self.assertEqual(candidate.status.value, "unresolved")
        self.assertEqual(candidate.candidate_target_ids, (ref.candidate_target_ids[0],))

    def test_references_respect_document_qualifiers_and_editions(self):
        access = analyze(ACCESS, "4           Access\n4.5         Framing\n4.6         Timing\n")
        other_edition = analyze(
            "etsi-en-303797-v2.0.0", "4           Access\n4.5         Framing\n"
        )
        geonet = analyze(
            GEONET,
            "2           References\n2.2         Informative references\n"
            "    [i.2]             ETSI EN 303 797: Access.\n"
            "    [i.3]             Other document.\n"
            "    [i.4]             ETSI EN 303 797 V2.0.0: Older access.\n"
            "4           Networking\n4.5         Local address\n"
            "Use ETSI EN 303 797 [i.2], clause 4.5, and clause 4.6.\n"
            "See clause 4.5 of ETSI EN 303 797 V2.1.1.\n"
            "See clause 4.5 of ETSI EN 303 797 V2.0.9.\n"
            "See clause 4.5 [i.3].\n",
            "5           Compatibility\n"
            "See clause 4.5 [i.4].\n"
            "See clause 4.5 of ETSI EN 303 797 V2.1.1 [i.4].\n",
        )
        _, references = semantics.analyze_semantics({
            analysis.document.document_id: analysis for analysis in (access, other_edition, geonet)
        })
        bibliography = next(ref for ref in references[GEONET] if ref.raw_text == "[i.2]")
        self.assertEqual(bibliography.target_node_id, f"{GEONET}:bibliography:i.2")
        clause_45 = [ref for ref in references[GEONET] if ref.raw_text == "clause 4.5"]
        self.assertEqual(
            [ref.status.value for ref in clause_45],
            ["ambiguous", "resolved", "unresolved", "unresolved", "resolved", "unresolved"],
        )
        self.assertEqual(clause_45[1].target_node_id, f"{ACCESS}:clause:4.5")
        self.assertEqual(clause_45[4].target_node_id, "etsi-en-303797-v2.0.0:clause:4.5")
        self.assertIn("disagrees", clause_45[5].reason)
        clause_46 = next(ref for ref in references[GEONET] if ref.raw_text == "clause 4.6")
        self.assertEqual(clause_46.status.value, "unresolved")
        self.assertEqual(clause_46.candidate_target_ids, (f"{ACCESS}:clause:4.6",))
