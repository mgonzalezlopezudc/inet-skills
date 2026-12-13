import importlib.util
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".agents/skills/inet-80211-walkthrough-writer/scripts/validate_walkthrough.py"
SPEC = importlib.util.spec_from_file_location("validate_walkthrough", SCRIPT)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
HEADER = ("| Claim | Status | Script-generated evidence | Runs/seeds | Scope or gap |\n"
          "|---|---|---|---|---|\n")
CLAIM = "| Delay | `PASS` | Delay plot | Run 0 | This seed only |\n"


class AnalysisPresentationValidationTest(unittest.TestCase):

    def test_all_template_prompts_are_rejected_in_finished_walkthroughs(self):
        template = validator.TEMPLATE.read_text(encoding="utf-8")
        tokens = re.findall(r"<[A-Za-z][^>]*>", template)
        self.assertIn("<central claim>", tokens)
        for token in tokens:
            with self.subTest(token=token):
                self.assertEqual([token], validator.unresolved_placeholders(token.replace(" ", "\n")))
        self.assertEqual(["TODO"], validator.unresolved_placeholders("TODO"))
        self.assertEqual([], validator.unresolved_placeholders(
            "<!-- BEGIN GENERATED: x -->\n<details>Data</details>\n<!-- END GENERATED: x -->"))

    def test_generated_markers_require_matching_pairs(self):
        start = "<!-- BEGIN GENERATED: scalar -->\n"
        end = "<!-- END GENERATED: scalar -->\n"
        for text in (end + start, start + end.replace("scalar", "pcap"),
                     start + start + end + end, start, end):
            with self.subTest(text=text):
                self.assertTrue(validator.validate_heading_ownership(text))

    def test_evidence_belongs_to_its_section(self):
        text = (
            "- PCAP: `NOT RUN`\n"
            "## [author] Evidence status\n"
            f"{HEADER}{CLAIM}"
            "## [author] Reproduction\n```sh\nrun_tests\n```\n"
            "## [author] Scalar and vector analysis\nDelay fell.\n"
            "## [author] PCAP statistics\nNo retries.\n"
            "## [author] Frame exchange analysis\nACK followed DATA.\n"
            "<!-- BEGIN GENERATED: frames -->\n![Timeline](frames.svg)\n<!-- END GENERATED: frames -->\n"
            "## [author] Cross-layer findings and verdict\nThe trace supports the claim.\n"
        )
        self.assertEqual([], validator.validate_evidence_sections(text))
        for value in ("`PASS`", "Delay fell.", "No retries.", "ACK followed DATA.", "![Timeline](frames.svg)",
                      "The trace supports the claim.", "```sh\nrun_tests\n```"):
            with self.subTest(value=value):
                self.assertTrue(validator.validate_evidence_sections(text.replace(value, "")))
        table = "| Time | Frame |\n|---|---|\n| 1 | ACK |"
        self.assertEqual([], validator.validate_evidence_sections(text.replace("![Timeline](frames.svg)", table)))
        for replacement in ("No plot: see above", "Frame exchange", "| Time | Frame |\n|---|---|"):
            self.assertTrue(validator.validate_evidence_sections(text.replace("![Timeline](frames.svg)", replacement)))

    def test_reversed_session_markers_are_reported(self):
        text = "<!-- END SCRIPT RESULTS SESSIONS -->\n<!-- BEGIN SCRIPT RESULTS SESSIONS -->"
        self.assertIn("ends before", validator.validate_session_ledger(text)[0])

    def test_ledger_keeps_author_outside_script_block(self):
        text = validator.TEMPLATE.read_text()
        self.assertEqual([], validator.validate_session_ledger(text))
        end = validator.SCRIPT_SESSIONS_END
        author = "`[author]` results sessions: `NOT RECORDED`."
        for invalid in (
            text.replace(f"{end}\n\n{author}", f"{author}\n{end}"),
            text.replace("`[script]` results sessions:", ""),
            text.replace("# Walkthrough:", "# Walkthrough\n\nIntro:"),
            text + "\n" + author, text + "\n" + end,
        ):
            self.assertTrue(validator.validate_session_ledger(invalid))

    def test_section_body_accepts_formatted_heading(self):
        text = (
            "## [author] **Scalar and vector analysis**\n\nBody.\n\n"
            "## [author] PCAP statistics\n\nPackets.\n"
        )
        self.assertIn(
            "Body.", validator.section_body(text, "Scalar and vector analysis")
        )

    def test_template_sections_are_unique_and_author_owned(self):
        text = validator.TEMPLATE.read_text()
        heading = "## [author] Scenario description"
        self.assertIn(heading, text)
        self.assertEqual([], validator.validate_required_sections(text))
        for replacement in ("", "#" + heading, heading.replace("author", "script"), heading + "\n" + heading):
            self.assertTrue(validator.validate_required_sections(text.replace(heading, replacement)))
        generated = "## [script] Results\nData"
        self.assertIn("Data", validator.section_body(heading + "\n" + generated, "Scenario description"))

    def test_detects_compact_table(self):
        self.assertTrue(validator.has_markdown_table(
            "| Configuration | Metric |\n|---|---:|\n| A | 1 |\n"
        ))

    def test_claims_require_status_in_every_data_row(self):
        self.assertFalse(validator.has_markdown_table(HEADER))
        self.assertFalse(validator.has_markdown_table(HEADER + "| | | | | |\n"))
        for rows in ("", "| Delay | `PASS` |", CLAIM + CLAIM.replace("`PASS`", "unknown")):
            with self.subTest(rows=rows):
                self.assertTrue(validator.validate_claims(HEADER + rows))
        self.assertEqual([], validator.validate_claims(
            HEADER + CLAIM + "| A \\| B | `NOT RUN` | Unavailable | None | Missing build |"))

    def test_claims_require_evidence_scope_and_runs(self):
        self.assertTrue(validator.validate_claims("| Claim | Status |\n|---|---|\n| Delay | `PASS` |"))
        for field in ("Delay", "`PASS`", "Delay plot", "Run 0", "This seed only"):
            with self.subTest(field=field):
                self.assertTrue(validator.validate_claims(HEADER + CLAIM.replace(f"| {field} |", "| |")))

    def test_accepts_plot_or_plain_no_plot_rationale(self):
        self.assertTrue(validator.has_plot_or_rationale(
            "![Timeline](timeline.png)\n"
        ))
        self.assertTrue(validator.has_plot_or_rationale(
            "No plot: a single value is clearer in the table.\n"
        ))

    def test_heading_ownership_follows_generated_boundaries(self):
        text = (
            "## [author] PCAP statistics\n"
            "<!-- BEGIN GENERATED: pcap -->\n"
            "### [script] Generated table\n"
            "<!-- END GENERATED: pcap -->\n"
            "## [author] Verdict\n"
        )
        self.assertEqual(validator.validate_heading_ownership(text), [])
        self.assertTrue(validator.validate_heading_ownership(
            text.replace("### [script]", "### [author]")
        ))
        self.assertTrue(validator.validate_heading_ownership(
            text.replace("## [author] Verdict", "## Verdict")
        ))

    def test_session_ledger_accepts_separate_owners_and_families(self):
        text = (
            "# Walkthrough\n\n"
            "<!-- BEGIN SCRIPT RESULTS SESSIONS -->\n"
            "`[script]` results sessions:\n"
            "- Scalar/vector: `20260726T160000Z`\n"
            "- PCAP: `NOT RUN`\n"
            "<!-- END SCRIPT RESULTS SESSIONS -->\n\n"
            "`[author]` results sessions: `20260725T120411Z`, "
            "`20260725T230151Z`.\n\n"
            "## [author] Evidence status\n"
        )
        self.assertEqual(validator.validate_session_ledger(text), [])
        self.assertTrue(validator.validate_session_ledger(
            text.replace("- PCAP: `NOT RUN`\n", "")
        ))
        for entry in ("- PCAP: `NOT RUN`\n- PCAP: `20260726T160000Z`",
                      "- PCAP: `NOT RUN, 20260726T160000Z`",
                      "- PCAP: `NOT RUN`\n- PCAP: invalid"):
            with self.subTest(entry=entry):
                self.assertTrue(validator.validate_session_ledger(text.replace("- PCAP: `NOT RUN`", entry)))
        for status in ("NOT RUN", "NOT RECORDED"):
            self.assertTrue(validator.validate_session_ledger(text.replace("20260725T120411Z", status)))

    def test_generated_analysis_is_not_treated_as_authored_content(self):
        text = (
            "Intro.\n"
            "<!-- BEGIN GENERATED: pcap -->\n"
            "| Frame | Count |\n|---|---:|\n| Data | 2 |\n"
            "![Packets](packets.png)\n"
            "<!-- END GENERATED: pcap -->\n"
            "Interpretation.\n"
        )
        authored = validator.strip_generated_blocks(text)
        self.assertNotIn("| Data |", authored)
        self.assertNotIn("![Packets]", authored)

    def test_rejects_author_created_analysis_presentations(self):
        base = (
            "## [author] Scalar and vector analysis\n\n"
            "{body}\n\n"
            "## [author] PCAP statistics\n\nInterpretation.\n\n"
            "## [author] Frame exchange analysis\n\nInterpretation.\n"
        )
        table = "| Metric | Value |\n|---|---:|\n| Delay | 1 |\n"
        self.assertTrue(validator.validate_analysis_ownership(base.format(body=table)))
        self.assertTrue(validator.validate_analysis_ownership(
            base.format(body="![Delay](delay.png)")
        ))
        self.assertTrue(validator.validate_analysis_ownership(
            base.format(body="```sh\nopp_scavetool query results.sca\n```")
        ))

    def test_accepts_script_generated_analysis_with_author_interpretation(self):
        text = (
            "## [author] Scalar and vector analysis\n\n"
            "The treatment lowers delay in this scope.\n\n"
            "<!-- BEGIN GENERATED: scalar -->\n"
            "### [script] Results\n"
            "| Metric | Value |\n|---|---:|\n| Delay | 1 |\n"
            "![Delay](delay.png)\n"
            "<!-- END GENERATED: scalar -->\n\n"
            "## [author] PCAP statistics\n\nInterpretation.\n\n"
            "## [author] Frame exchange analysis\n\nInterpretation.\n"
        )
        self.assertEqual(validator.validate_analysis_ownership(text), [])


if __name__ == "__main__":
    unittest.main()
