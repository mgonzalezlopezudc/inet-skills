from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import jsonschema


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".agents" / "scripts" / "normalize_verification.py"
SPEC = importlib.util.spec_from_file_location("normalize_verification", SCRIPT)
assert SPEC and SPEC.loader
NORMALIZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(NORMALIZER)
FIXTURES = ROOT / "tests" / "skill-suite" / "fixtures" / "verification"
SCHEMA = json.loads(
    (ROOT / ".agents" / "schemas" / "verification-result-v1.schema.json").read_text()
)


class VerificationNormalizerTest(unittest.TestCase):
    def normalize(self, fixture: str, runner: str, exit_code: int) -> dict:
        return self.normalize_text((FIXTURES / fixture).read_text(), runner, exit_code)

    def normalize_text(self, text: str, runner: str, exit_code: int) -> dict:
        result = NORMALIZER.normalize(
            text=text,
            runner=runner,
            command=f"run {runner}",
            working_directory="/work/inet",
            build_mode="debug",
            selector="Focused.*",
            configuration="Demo" if runner in {"fingerprint", "opp_repl"} else None,
            run=0 if runner in {"fingerprint", "opp_repl"} else None,
            seed=1 if runner in {"fingerprint", "opp_repl"} else None,
            exit_code=exit_code,
            artifacts=["/tmp/run.log"],
            flaky=False,
        )
        jsonschema.validate(result, SCHEMA)
        return result

    def test_unit_pass(self) -> None:
        result = self.normalize("unit-pass.log", "unit", 0)
        self.assertEqual("PASS", result["status"])
        self.assertEqual(2, result["cases_executed"])
        self.assertIsNone(result["first_causal_failure"])

    def test_assertion_failure(self) -> None:
        result = self.normalize("unit-assertion-failure.log", "unit", 1)
        self.assertEqual("FAIL", result["status"])
        self.assertEqual("assertion", result["first_causal_failure"]["kind"])

    def test_module_build_error(self) -> None:
        result = self.normalize("module-build-error.log", "module", 2)
        self.assertEqual("ERROR", result["status"])
        self.assertIsNone(result["cases_executed"])
        self.assertEqual("build", result["first_causal_failure"]["kind"])

    def test_native_counts_are_not_failure_diagnostics(self) -> None:
        summary = "PASS: 0 FAIL: 1 ERROR: 0 EXPECTEDFAIL: 0 SKIPPED: 0\nAggregate result: FAIL\n"
        result = self.normalize_text(summary, "unit", 1)
        self.assertEqual("FAIL", result["status"])
        self.assertIsNone(result["first_causal_failure"])
        result = self.normalize_text("Assertion failed\n" + summary, "module", 1)
        self.assertEqual("assertion", result["first_causal_failure"]["kind"])

    def test_native_omnetpp_summary(self) -> None:
        cases = (
            ("PASS", 0, (2, 0, 0, 0, 0), "PASS", 2),
            ("FAIL", 1, (1, 1, 0, 0, 0), "FAIL", 2),
            ("ERROR", 1, (0, 0, 1, 0, 0), "ERROR", 1),
            ("PASS", 0, (0, 0, 0, 1, 0), "PASS", 1),
            ("PASS", 0, (0, 0, 0, 0, 1), "NOT_RUN", 0),
        )
        for aggregate, exit_code, counts, status, executed in cases:
            with self.subTest(counts=counts):
                passed, failed, errored, expected, skipped = counts
                log = (
                    f"PASS: {passed}   FAIL: {failed}   ERROR: {errored}   "
                    f"EXPECTEDFAIL: {expected}   SKIPPED: {skipped}\n\n"
                    f"Aggregate result: {aggregate}\n"
                )
                result = self.normalize_text(log, "module", exit_code)
                self.assertEqual((status, executed), (result["status"], result["cases_executed"]))

    def test_selected_cases_in_a_dry_run_were_not_executed(self) -> None:
        result = self.normalize_text(
            "Selected 1 test\nTested test (1 sequential): SKIP (expected) (Dry run)\n",
            "opp_repl",
            0,
        )
        self.assertEqual(("NOT_RUN", 0), (result["status"], result["cases_executed"]))

    def test_zero_selection_is_not_run(self) -> None:
        result = self.normalize("zero-selection.log", "unit", 0)
        self.assertEqual("NOT_RUN", result["status"])
        self.assertEqual(0, result["cases_executed"])

    def test_empty_map_selection_without_task_summary(self) -> None:
        for fixture in ("opp-repl-empty-validation.log", "opp-repl-empty-map.log"):
            result = self.normalize(fixture, "opp_repl", 0)
            self.assertEqual(("NOT_RUN", 0), (result["status"], result["cases_executed"]))
            self.assertEqual("ERROR", self.normalize(fixture, "opp_repl", 1)["status"])
        message = "Selected 0 of 5 simulations for the changes worktree\n"
        result = self.normalize_text(message, "fingerprint", 0)
        self.assertEqual(("NOT_RUN", 0), (result["status"], result["cases_executed"]))
        result = self.normalize_text(message + "Tested cases (1 sequential): PASS", "opp_repl", 0)
        self.assertEqual(("PASS", 1), (result["status"], result["cases_executed"]))

    def test_malformed_output_is_inconclusive(self) -> None:
        result = self.normalize("malformed-output.log", "unit", 0)
        self.assertEqual("INCONCLUSIVE", result["status"])
        self.assertIsNone(result["cases_executed"])

    def test_missing_capability_is_explicit_not_run(self) -> None:
        result = NORMALIZER.normalize(
            text="opp_repl: command not found",
            runner="opp_repl",
            command="opp_repl",
            working_directory="/work/inet",
            build_mode="debug",
            selector=None,
            configuration=None,
            run=None,
            seed=None,
            exit_code=127,
            artifacts=[],
            flaky=False,
            not_run_reason="opp_repl executable unavailable",
        )
        jsonschema.validate(result, SCHEMA)
        self.assertEqual("NOT_RUN", result["status"])
        self.assertIsNone(result["cases_executed"])
        self.assertEqual("opp_repl executable unavailable", result["not_run_reason"])

    def test_expected_approved_baseline_change_remains_fact_only(self) -> None:
        result = NORMALIZER.normalize(
            text=(FIXTURES / "fingerprint-expected-change.log").read_text(),
            runner="fingerprint",
            command="opp_update_fingerprint_test_results --load @opp -p inet -m debug -f Demo",
            working_directory="/work/inet",
            build_mode="debug",
            selector="Demo",
            configuration="Demo",
            run=0,
            seed=1,
            exit_code=0,
            artifacts=["/work/inet/tests/fingerprint/store.json"],
            flaky=False,
            changed_result_expected=True,
            changed_result_approved=True,
        )
        jsonschema.validate(result, SCHEMA)
        self.assertEqual("INCONCLUSIVE", result["status"])
        self.assertEqual(
            {"observed": True, "expected": True, "approved": True},
            result["changed_result"],
        )

    def test_fingerprint_mismatch(self) -> None:
        result = self.normalize("fingerprint-failure.log", "fingerprint", 1)
        self.assertEqual("FAIL", result["status"])
        self.assertTrue(result["changed_result"]["observed"])

    def test_opp_repl_pass_and_error(self) -> None:
        passed = self.normalize("opp-repl-pass.log", "opp_repl", 0)
        errored = self.normalize("opp-repl-error.log", "opp_repl", 1)
        self.assertEqual(("PASS", 3), (passed["status"], passed["cases_executed"]))
        self.assertEqual(("ERROR", 1), (errored["status"], errored["cases_executed"]))

    def test_opp_repl_single_console_summary(self) -> None:
        for summary, code, status, changed in (
            ("Tested test (1 sequential): PASS", 0, "PASS", False),
            ("Tested test (1 sequential): FAIL (unexpected)\n   FAIL (unexpected)", 1, "FAIL", None),
            ("Tested test (1 concurrent): FAIL (expected)", 0, "PASS", None),
            ("Updated task (1 sequential): UPDATE (unexpected)", 1, "ERROR", True),
            ("Updated task (1 concurrent): KEEP", 0, "PASS", False),
        ):
            with self.subTest(summary=summary):
                result = self.normalize_text("Earlier tasks: 2 PASS\n◉ " + summary, "opp_repl", code)
                self.assertEqual((status, 1), (result["status"], result["cases_executed"]))
                self.assertIs(changed, result["changed_result"]["observed"])

    def test_outer_summary_counts_groups_even_when_failure_details_follow(self):
        for mode in ("concurrent", "sequential"):
            with self.subTest(mode=mode):
                prefix = f"◉ Tested fingerprint test (2 {mode}): "
                passed = prefix + "2 PASS\n"
                failed = (prefix + "2 TOTAL, 1 PASS, 1 FAIL (unexpected)\n"
                          "  Tested ingredient (3 sequential): 3 TOTAL, 2 PASS, 1 FAIL (unexpected)\n"
                          "     FAIL (unexpected)\n")
                for log, code, status in ((passed, 0, "PASS"), (failed, 1, "FAIL")):
                    result = self.normalize_text(log, "fingerprint", code)
                    self.assertEqual((status, 2), (result["status"], result["cases_executed"]))
                empty = passed + f"◉ Tested fingerprint test (0 {mode}): 0 TOTAL\n"
                result = self.normalize_text(empty, "fingerprint", 0)
                self.assertEqual(("NOT_RUN", 0), (result["status"], result["cases_executed"]))

    def test_native_simulation_comparison_summaries(self):
        for summary, status, count, changed in (
            ("(1 sequential): IDENTICAL", "PASS", 1, False),
            ("(1 sequential): DIFFERENT (unexpected)\n   DIFFERENT (unexpected)", "INCONCLUSIVE", 1, True),
            ("(2 concurrent): 2 TOTAL, 1 IDENTICAL, 1 DIVERGENT (unexpected)", "INCONCLUSIVE", 2, True),
            ("(3 sequential): 3 TOTAL, 1 IDENTICAL, 1 DIFFERENT (unexpected), 1 SKIP (unexpected)",
             "FAIL", 2, True),
            ("(3 sequential): 3 TOTAL, 1 IDENTICAL, 1 DIFFERENT (unexpected), 1 SKIP (expected)",
             "INCONCLUSIVE", 2, True),
            ("(2 concurrent): 2 TOTAL, 1 DIFFERENT, 1 ERROR", "ERROR", 2, True),
            ("(2 concurrent): 2 IDENTICAL in 0:00:02", "PASS", 2, False),
        ):
            with self.subTest(summary=summary):
                result = self.normalize_text("simulation comparison " + summary, "opp_repl", 0)
                self.assertEqual((status, count), (result["status"], result["cases_executed"]))
                self.assertIs(changed, result["changed_result"]["observed"])

    def test_change_detection_requires_comparison_evidence(self):
        for message in ("Running different configurations", "DIFFERENT settings", "divergent inputs",
                        "Selection: 2 different configurations", "Result: DIFFERENT settings"):
            log = message + "\nTested test (1 sequential): PASS"
            result = self.normalize_text(log, "opp_repl", 0)
            self.assertEqual("PASS", result["status"])
            self.assertFalse(result["changed_result"]["observed"])
        for message in ("Comparison: DIVERGENT", "Result: DIFFERENT", "FAIL (1 different)",
                        "Statistical comparison result: DIFFERENT, summary: 3 IDENTICAL, 1 DIFFERENT",
                        "FAIL (20 compared, 1 only_current)", "Fingerprint mismatch! calculated: x"):
            self.assertTrue(self.normalize_text(message, "opp_repl", 1)["changed_result"]["observed"])

    def test_run_number_is_not_a_case_count(self):
        for count, summary in ((1, "FAIL (unexpected)"), (2, "2 TOTAL, 1 PASS, 1 FAIL (unexpected)")):
            with self.subTest(count=count):
                log = (f"◉ Tested test ({count} sequential): {summary}\n"
                       "  examples/test -r 7 FAIL (unexpected)\n")
                result = self.normalize_text(log, "opp_repl", 1)
                self.assertEqual(("FAIL", count), (result["status"], result["cases_executed"]))

    def test_expected_outcomes_do_not_mask_causal_failure(self):
        log = ("case expected-error: ERROR (expected)\n"
               "case known: FAIL (expected) (Fingerprint mismatch)\n"
               "case wrong: FAIL (unexpected)\n"
               "Ran 3 tests\nTest results differ from expected results\n")
        failure = self.normalize_text(log, "fingerprint", 1)["first_causal_failure"]
        self.assertEqual(("mismatch", 3), (failure["kind"], failure["source_line"]))
        mixed = "Tested cases: 2 TOTAL, 1 ERROR (expected), 1 FAIL (unexpected)"
        self.assertEqual("mismatch", self.normalize_text(mixed, "opp_repl", 1)["first_causal_failure"]["kind"])

    def test_opp_repl_single_result_repr(self) -> None:
        passed = self.normalize("opp-repl-single-pass.log", "opp_repl", 0)
        failed = self.normalize("opp-repl-single-fail.log", "opp_repl", 1)
        self.assertEqual(("PASS", 1), (passed["status"], passed["cases_executed"]))
        self.assertEqual(("FAIL", 1), (failed["status"], failed["cases_executed"]))

    def test_nonzero_exit_overrides_single_pass_summary(self) -> None:
        result = self.normalize("opp-repl-single-pass.log", "opp_repl", 1)
        self.assertEqual(("ERROR", 1), (result["status"], result["cases_executed"]))

    def test_nonzero_exit_overrides_expected_single_summary(self) -> None:
        result = self.normalize_text("Fingerprint test result: FAIL (expected)\n", "fingerprint", 1)
        self.assertEqual(("ERROR", 1), (result["status"], result["cases_executed"]))

    def test_nonzero_exit_overrides_aggregate_pass_summary(self) -> None:
        result = self.normalize("opp-repl-pass.log", "opp_repl", 1)
        self.assertEqual(("ERROR", 3), (result["status"], result["cases_executed"]))

    def test_opp_repl_empty_result_is_not_run(self) -> None:
        empty = self.normalize("opp-repl-empty.log", "opp_repl", 0)
        self.assertEqual(("NOT_RUN", 0), (empty["status"], empty["cases_executed"]))

    def test_fingerprint_expected_result_semantics(self) -> None:
        expected = self.normalize("fingerprint-expected-results.log", "fingerprint", 0)
        unexpected = self.normalize("fingerprint-unexpected-pass.log", "fingerprint", 1)
        self.assertEqual(("PASS", 3), (expected["status"], expected["cases_executed"]))
        self.assertEqual(("FAIL", 1), (unexpected["status"], unexpected["cases_executed"]))

    def test_totals_exclude_unexecuted_cases(self):
        for summary, status, executed in (
            ("2 TOTAL, 1 PASS, 1 SKIP (expected)", "PASS", 1),
            ("2 TOTAL, 1 SKIP (expected), 1 CANCEL (expected)", "NOT_RUN", 0),
            ("Test result: SKIP (expected)", "NOT_RUN", 0),
        ):
            result = self.normalize_text("Tested simulations: " + summary, "opp_repl", 0)
            self.assertEqual((status, executed), (result["status"], result["cases_executed"]))

    def test_update_outcomes_and_execution_errors_are_independent(self):
        for summary, code, status, observed in (
            ("Fingerprint update summary: 2 KEEP", 0, "PASS", False),
            ("Fingerprint update result: KEEP", 0, "PASS", False),
            ("Fingerprint update summary: 2 TOTAL, 1 UPDATE, 1 ERROR", 1, "ERROR", True),
            ("Fingerprint update summary: 1 INSERT", 1, "ERROR", True),
            ("Updated update fingerprint (1 sequential): INSERT (unexpected)", 0, "INCONCLUSIVE", True),
            ("Fingerprint update summary: 1 UPDATE\nTest results equals to expected results", 0, "INCONCLUSIVE", True),
        ):
            with self.subTest(summary=summary):
                result = self.normalize_text(summary, "fingerprint", code)
                self.assertEqual(status, result["status"])
                self.assertIs(observed, result["changed_result"]["observed"])
                if "1 ERROR" in summary:
                    self.assertEqual("runner", result["first_causal_failure"]["kind"])

    def test_explicit_unknown_disables_observation_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            args = ["--runner", "fingerprint", "--input", str(FIXTURES / "opp-repl-single-pass.log"),
                    "--command", "test", "--working-directory", directory, "--output", str(path)]
            for flags, value in [([], False), (["--changed-result-observed", "unknown"], None)]:
                self.assertEqual(0, NORMALIZER.main(args + flags))
                self.assertIs(value, json.loads(path.read_text())["changed_result"]["observed"])

    def test_fingerprint_update_cli_preserves_run_type(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "update.log"
            log.write_text("Updated update fingerprint (1 sequential): UPDATE (unexpected) in 0.001\n")
            output = Path(directory) / "result.json"
            args = ["--runner", "fingerprint", "--input", str(log), "--command", "update",
                    "--working-directory", directory, "--exit-code", "0", "--output", str(output)]
            for flag, value, expected in (("--run", "0", 0), ("--run-filter", "0", "0"),
                                          ("--run", "$distance==200", "$distance==200")):
                self.assertEqual(0, NORMALIZER.main(args + [flag, value]))
                result = json.loads(output.read_text())
                self.assertEqual(expected, result["run"])
                self.assertEqual("INCONCLUSIVE", result["status"])
                self.assertTrue(result["changed_result"]["observed"])

    def test_cli_default_schema_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                0,
                NORMALIZER.main(
                    [
                        "--runner",
                        "unit",
                        "--input",
                        str(FIXTURES / "unit-pass.log"),
                        "--command",
                        "unit command",
                        "--working-directory",
                        "/work/inet",
                        "--exit-code",
                        "0",
                        "--output",
                        str(Path(directory) / "result.json"),
                    ]
                ),
            )


if __name__ == "__main__":
    unittest.main()
