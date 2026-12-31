import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

try:
    from . import main
except ImportError:
    import main


class StandardsMainTest(unittest.TestCase):
    def test_page_labels_preserve_gaps_and_merge_overlapping_spans(self):
        for spans, expected in [
            ([(35, 35)], "p35"),
            ([(35, 35), (37, 37)], "pp35,37"),
            ([(35, 36), (36, 36), (37, 37)], "pp35-37"),
            ([(35, 36), (39, 40), (42, 42)], "pp35-36,39-40,42"),
        ]:
            with self.subTest(spans=spans):
                item = {"source_spans": [
                    {"pdf_page_start": start, "pdf_page_end": end} for start, end in spans
                ]}
                self.assertEqual(main._pages(item), expected)

    def test_status_reports_selected_and_total_pages(self):
        for selection, expected in [(None, "pages=108 "), ([17, 19, 22, 27, 28, 35, 37, 38], "pages=8/108 ")]:
            document = {
                "document_id": "anep-87-a-v2", "state": "partial" if selection else "fresh",
                "extracted_pdf_pages": selection, "pdf_page_count": 108, "source_sha256": "a" * 64,
            }
            output = io.StringIO()
            with redirect_stdout(output):
                main.print_status({
                    "corpus_state": "ready", "format": "test", "format_version": 2,
                    "extractor_state": "fresh", "output_dir": "test", "corpus_error": None,
                    "documents": [document], "source_errors": [],
                })
            self.assertIn(expected, output.getvalue())

    def test_command_surface(self):
        parser = main.create_parser()
        choices = next(
            action.choices
            for action in parser._actions
            if getattr(action, "choices", None)
        )
        self.assertEqual(
            {
                "build",
                "status",
                "check-archive",
                "check-clauses",
                "lint",
                "get",
                "search",
                "refs",
                "referenced-by",
                "define",
            },
            set(choices),
        )

    def test_check_clauses_checks_each_index_before_printing_ids(self):
        rr = main.processor.RR_VOLUME_2
        fresh = dict(corpus_state="ready", extractor_state="fresh", source_errors=[], corpus_error=None)
        ip = dict(document_id="rfc791", state="fresh", pdf_page_count=51, extracted_pdf_pages=None)
        first = dict(fresh, documents=[ip], manifest={"documents": [ip]})
        appendix = dict(document_id=rr, state="partial", pdf_page_count=811,
                        extracted_pdf_pages=list(range(332, 338)))
        args = ["check-clauses", "--clause", "rfc791.txt", "ip", "rfc791", "3.2",
                "--clause", "regulations.pdf", "rr", rr, "18"]
        nodes = ["rfc791:clause:3.2", f"{rr}:clause:18"]
        volume = dict(appendix, state="fresh", extracted_pdf_pages=None)
        for change, expected in [({}, 0), ({"extractor_state": "stale"}, 1),
                                 ({"documents": [volume], "manifest": {"documents": [volume]}}, 0),
                                 ({"corpus_state": "missing"}, 1),
                                 ({"source_errors": [{"error": "bad source"}]}, 1),
                                 ({"documents": [dict(appendix, state="stale")]}, 1),
                                 ({"manifest": {"documents": [dict(appendix, pdf_page_count=810)]}}, 1),
                                 ({"documents": [dict(appendix, extracted_pdf_pages=list(range(331, 337)))]}, 1)]:
            second = dict(fresh, documents=[appendix], manifest={"documents": [appendix]})
            second.update(change)
            output = io.StringIO()
            with self.subTest(change=change), redirect_stdout(output), redirect_stderr(io.StringIO()), \
                    mock.patch.object(main.processor, "status", side_effect=[first, second]) as status, \
                    mock.patch.object(main.processor, "get", side_effect=[{"node_id": n} for n in nodes]) as get:
                self.assertEqual(main.main(args), expected)
                self.assertEqual(output.getvalue().splitlines(), [] if expected else nodes)
                self.assertEqual(get.call_count, 1 if expected else 2)
                status.assert_called_with(output_dir=main.Path("rr"), pdfs=["regulations.pdf"])

    def test_check_clause_rejects_wrong_edition_or_label(self):
        doc = dict(document_id="rfc791", state="fresh", pdf_page_count=51, extracted_pdf_pages=None)
        state = dict(corpus_state="ready", extractor_state="fresh", source_errors=[], documents=[doc],
                     manifest={"documents": [doc]})
        with mock.patch.object(main.processor, "status", return_value=state), \
                mock.patch.object(main.processor, "get", return_value={"node_id": "rfc791:clause:3.1"}) as get:
            with self.assertRaises(ValueError):
                main.check_clause("rfc791.txt", "ip", "rfc1122", "3.2")
            get.assert_not_called()
            with self.assertRaises(ValueError):
                main.check_clause("rfc791.txt", "ip", "rfc791", "3.2")
            get.return_value = {"type": "reviewed-heading"}
            with self.assertRaisesRegex(ValueError, "no canonical clause"):
                main.check_clause("rfc791.txt", "ip", "rfc791", "3.2")

    def test_get_passes_heading_selector_and_prints_locator(self):
        span = dict(locator="example@10:20", disposition="heading", pdf_page_start=7)
        item = dict(type="reviewed-heading", document_id="example", kind="table", label="2",
                    occurrence=2, occurrence_count=3, source_spans=[span], text="Table 2")
        output = io.StringIO()
        with mock.patch.object(main.processor, "get", return_value=item) as get, redirect_stdout(output):
            self.assertEqual(main.main(["get", "table", "2", "--document", "example", "--occurrence", "2"]), 0)
        self.assertEqual(get.call_args.kwargs["occurrence"], 2)
        self.assertIn("reviewed heading 2 of 3", output.getvalue())
        self.assertIn("example@10:20", output.getvalue())

    def test_get_exact_clause_dispatches_document_and_options(self):
        item = {
            "node_id": "ieee80211-2024:clause:10.25.2",
            "page_start": 1,
            "page_end": 1,
            "title": "Block Ack",
            "source_spans": [],
            "text": "body",
        }
        with mock.patch.object(main.processor, "get", return_value=item) as get:
            with redirect_stdout(io.StringIO()):
                result = main.main(
                    [
                        "get",
                        "clause",
                        "10.25.2",
                        "--document",
                        "ieee80211-2024",
                        "--children",
                        "--json",
                    ]
                )
        self.assertEqual(0, result)
        get.assert_called_once_with(
            output_dir=main.Path("standards/processed"),
            document_id="ieee80211-2024",
            include_children=True,
            include_ancestors=False,
            context_characters=0,
            kind="clause",
            label="10.25.2",
        )

    def test_get_reports_invalid_node_identifier(self):
        with mock.patch.object(
            main.processor, "get", side_effect=ValueError("node_id is not canonical")
        ):
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = main.main(["get", "invalid-node-id"])
        self.assertEqual(1, result)
        self.assertIn("node_id is not canonical", stderr.getvalue())

    def test_refs_dispatches_the_exact_node_selector(self):
        result_value = {
            "node": {"node_id": "ieee80211-2024:clause:10.25.2"},
            "direction": "outgoing",
            "total": 0,
            "limit": 20,
            "references": [],
        }
        with mock.patch.object(
            main.processor, "refs", return_value=result_value
        ) as refs:
            with redirect_stdout(io.StringIO()):
                result = main.main(
                    [
                        "refs",
                        "clause",
                        "10.25.2",
                        "--document",
                        "ieee80211-2024",
                        "--limit",
                        "20",
                        "--json",
                    ]
                )
        self.assertEqual(0, result)
        refs.assert_called_once_with(
            output_dir=main.Path("standards/processed"),
            document_id="ieee80211-2024",
            limit=20,
            kind="clause",
            label="10.25.2",
        )

    def test_define_dispatches_term_and_document(self):
        item = {
            "node_id": "ieee80211-2024:definition:access%20point",
            "page_start": 1,
            "page_end": 1,
            "title": "access point",
            "source_spans": [],
            "text": "access point: definition",
        }
        with mock.patch.object(main.processor, "define", return_value=item) as define:
            with redirect_stdout(io.StringIO()):
                result = main.main(
                    [
                        "define",
                        "access point",
                        "--document",
                        "ieee80211-2024",
                        "--json",
                    ]
                )
        self.assertEqual(0, result)
        define.assert_called_once_with(
            output_dir=main.Path("standards/processed"),
            term="access point",
            document_id="ieee80211-2024",
        )


if __name__ == "__main__":
    unittest.main()
