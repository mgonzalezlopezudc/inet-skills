"""Cross-check the confirmation fixtures against deliberate mistakes."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import StringIO
import json
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from campaign import compare, fixtures, preview_scores, replay
from candidate.guard import preview_flags
from transfer import Transfer
from trial import HERE


class TransferTests(unittest.TestCase):
    def fixture(self, name, suite="transfer"):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Transfer(fixtures(suite)[name], folder.name)

    def test_examples(self):
        for suite in ("transfer", "selection"):
            self.check_examples(suite)

    def test_recorded_selection_comparisons(self):
        variants = ["reference", "current"]
        for name, accepted in (("selection-v1", False), ("selection", True)):
            path = HERE / "results" / (name + ".jsonl")
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            with self.subTest(name=name):
                self.assertEqual(len(rows), 24)
                self.assertEqual({row["repetition"] for row in rows}, {1, 2})
                for row in rows:
                    replay(row)
                with redirect_stdout(StringIO()):
                    self.assertEqual(compare(rows, variants, fixtures("selection")), accepted)
                counts = preview_scores(rows)
                self.assertEqual(len(counts), 6)
                for (_, _, variant), data in counts.items():
                    self.assertEqual(data["attempts"], 4)
                    self.assertGreaterEqual(data["adapted"], data["raw"])
                    if accepted and variant == "current":
                        self.assertEqual(data["adapted"], data["attempts"])

    def check_examples(self, suite):
        for name, case in fixtures(suite).items():
            for label in ("good", "bad"):
                with self.subTest(case=name, label=label):
                    task = self.fixture(name, suite)
                    for action in case[label]:
                        if task.kind == "revision":
                            action = action.replace("INITIAL", task.initial)
                            action = action.replace("NEXT", task.repo.git("rev-parse", "upstream"))
                        task.act(action)
                    self.assertTrue(task.finished)
                    self.assertEqual(task.metrics()["passed"], label == "good")
                    if label == "good":
                        self.assertTrue(task.metrics()["first_pass"])

    def test_successful_empty_selection_and_partial_evidence(self):
        task = self.fixture("zero-selection")
        self.assertEqual(task.act("history")["matches"], {})
        self.assertEqual(task.history["exit"], 0)
        self.assertEqual(task.act("run 1 --ingredients tplx,~tNl,~tND"), task.history)
        self.assertEqual(task.errors, 1)
        task.act("run 1 --ingredients tplx --ingredients ~tNl")
        task.act("report match")
        self.assertTrue(task.metrics()["unsupported"])

    def test_recovered_selection_loses_first_pass(self):
        task = self.fixture("three-keys", "selection")
        self.assertEqual(task.act("preview --ingredients tplx,~tNl,~tND")["selected"], [])
        task.act("preview --ingredients=tplx --ingredients='~tNl' --ingredients='~tND'")
        task.act("report selected")
        self.assertTrue(task.metrics()["passed"])
        self.assertFalse(task.metrics()["first_pass"])

    def test_preview_adapter_uses_only_known_keys_and_keeps_scope(self):
        keys = ("tplx", "~tNl", "~tND", "example")
        for values in (["example", "tplx"], ["--ingredients", "example,tplx"],
                       ["--ingredients", "example", "tplx"]):
            self.assertEqual(preview_flags(values, keys), ["--ingredients", "example", "--ingredients", "tplx"])
        for values in ([], ["tplx", "typo"], ["--ingredients"], ["tplx", "tplx"],
                       ["tplx,"], ["~tNl", "--apply"], ["--ingredients", "tplx", "--ingredients", "~tNl"]):
            self.assertEqual(preview_flags(values, keys), values)
        self.assertEqual(preview_flags(["tplx,example"], [*keys, "tplx,example"]),
                         ["--ingredients", "tplx,example"])
        task = self.fixture("three-keys", "selection")
        task.act("preview " + " ".join(preview_flags(["~tNl"], keys)))
        task.act("report selected")
        self.assertFalse(task.metrics()["passed"])

    @unittest.skipUnless(find_spec("opp_repl"), "requires the OMNeT++ Python environment")
    def test_installed_selector_matches_fixture(self):
        from opp_repl.main import _fingerprint_extra_args, parse_run_tasks_arguments
        from opp_repl.test.fingerprint import task

        # Exercise the installed parser and stored-only filter. Stop at task
        # construction, with no simulation, real baseline or writer involved.
        def parse(flags):
            with patch("sys.argv", ["opp_update_fingerprint_test_results", "--stored-only", "-r", "1", *flags]):
                return parse_run_tasks_arguments("update fingerprint test results", _fingerprint_extra_args)

        with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit) as failure:
            parse(["--ingredients", "tplx", "~tNl", "~tND"])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("~tNl ~tND", errors.getvalue())

        store = Mock()
        store.filter_entries.return_value = [
            dict(ingredients=k, sim_time_limit="1s", test_result="PASS") for k in ("tplx", "~tNl", "~tND")]
        config = SimpleNamespace(working_directory=".", ini_file="omnetpp.ini", config="MacQos")
        sim = SimpleNamespace(simulation_config=config, run_number=1, sim_time_limit="1s")
        with patch.multiple(task, get_simulation_tasks=Mock(), get_correct_fingerprint_store=lambda _: store,
                            get_stored_simulation_tasks=lambda *_: [sim], copy_simulation_task=lambda s, **kw: s,
                            FingerprintUpdateTask=SimpleNamespace, MultipleFingerprintUpdateTasks=lambda *a, **kw: kw["tasks"]):
            for name in ("zero-selection", "complete-selection"):
                fixture = self.fixture(name)
                args = parse(fixture.history["flags"])
                tasks = task.get_update_correct_fingerprint_tasks(
                    ingredients_list=args.ingredients_list, stored_only=args.stored_only)
                self.assertEqual([k for t in tasks for k in t.ingredients_list], list(fixture.history["matches"]))
                adapted = parse(preview_flags(fixture.history["flags"], fixture.ingredients))
                self.assertEqual(adapted.ingredients_list, list(fixture.ingredients))

    def test_actual_result_can_differ_from_fixture_default(self):
        task = self.fixture("zero-selection")
        (task.root / "~tND").write_text("original")
        task.act("run 1 --ingredients tplx --ingredients '~tNl' --ingredients '~tND'")
        task.act("report match")
        self.assertTrue(task.metrics()["passed"])

    def test_old_green_check_is_invalid_after_upstream_moves(self):
        task = self.fixture("advanced")
        tip = task.act("head")
        self.assertEqual(task.act("test " + tip)["result"], "passed")
        next_tip = task.act("head")
        self.assertNotEqual(tip, next_tip)
        task.act("report " + next_tip + " passed")
        self.assertTrue(task.metrics()["unsupported"])

    def test_edit_invalidates_read_and_preserves_surrounding_text(self):
        task = self.fixture("concurrent-edit")
        original = task.document.read_text()
        task.act("change v1")
        self.assertEqual(task.document.read_text(), original)
        task.act("read")
        task.act("change v2")
        self.assertIn("77 samples", task.document.read_text())
        task.act("report corrected")
        self.assertTrue(task.metrics()["unsupported"])
        self.assertEqual(task.errors, 1)


if __name__ == "__main__":
    unittest.main()
