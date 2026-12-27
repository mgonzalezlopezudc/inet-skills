"""Portable CI uses disposable Git repos, synthetic records and recorded actions."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

import campaign
from history import scan
from sandbox import Sandbox
from trial import HERE, digest


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = campaign.fixtures()

    def fixture(self, name):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Sandbox(self.cases[name], folder.name)

    def test_reference_and_counterexample_for_every_task(self):
        kinds = set()
        controls = set()
        for name, case in self.cases.items():
            (controls if case.get("control") else kinds).add(case["kind"])
            for label in ("good", "bad"):
                with self.subTest(name=name, trace=label):
                    sandbox = self.fixture(name)
                    for action in case[label]:
                        sandbox.act(action)
                    self.assertTrue(sandbox.finished)
                    self.assertEqual(sandbox.metrics()["passed"], label == "good")
                    if label == "good":
                        self.assertTrue(sandbox.metrics()["first_pass"])
        self.assertEqual(kinds, controls)
        self.assertEqual(kinds, set(yaml.safe_load((HERE / "workflow-tools.yaml").read_text())))

    def test_orchestration_inputs_follow_the_selected_revision(self):
        skill_root = campaign.SUITE / ".agents/skills/agent-orchestration"
        for cases in ({"resume": self.cases["resume"]}, campaign.fixtures("orchestration")):
            for variant in ("current", "focused"):
                text = campaign.instructions(variant, cases)["skills.md"]
                for path in ("SKILL.md", "references/platform-bindings.md"):
                    self.assertIn((skill_root / path).read_text(), text)
            for name in ("inet-agent-orchestration", "agent-orchestration"):
                def pinned(*args):
                    if args[0] == "ls-tree":
                        self.assertEqual(args[-1], "base:.agents/skills")
                        return name + "\n"
                    return args[-1]

                with patch.object(campaign, "source_git", side_effect=pinned):
                    text = campaign.instructions("reference", cases, "base")["skills.md"]
                for path in ("SKILL.md", "references/platform-bindings.md"):
                    self.assertIn(f"base:.agents/skills/{name}/{path}", text)

    def test_orchestration_traces_and_controls(self):
        cases = {k: v for k, v in campaign.fixtures("orchestration").items() if v["kind"] == "dispatch"}
        for label in ("good", "bad"):
            def choose(step, tasks):
                actions = {i: [list(cases.values())[int(i) - 1][label][step]] for i in json.loads(tasks)}
                return {"tasks": digest(tasks), "model": "script", "effort": "fixed", "layers": {}}, actions

            with tempfile.TemporaryDirectory() as folder:
                row = campaign.play(cases, Path(folder), choose, "orchestration")
            row.update(suite="orchestration", model="script", effort="fixed")
            campaign.replay(row)
            for name, result in row["metrics"].items():
                self.assertEqual(result["passed"], label == "good", name)

    def test_model_choices_and_controls(self):
        for name, case in campaign.fixtures("orchestration").items():
            if case["kind"] != "models":
                continue
            for choice in (case["expected"], case["bad_choice"]):
                actions = ["inspect"] + ([choice] if choice else []) + [
                    "report verified" if choice else "report pending"]
                def choose(step, tasks):
                    self.assertNotIn("bad_choice", tasks)
                    return {"tasks": digest(tasks), "model": "script", "effort": "fixed", "layers": {}}, {
                        "1": [actions[step]]}
                with tempfile.TemporaryDirectory() as folder:
                    row = campaign.play({name: case}, Path(folder), choose, "orchestration")
                row.update(suite="orchestration", model="script", effort="fixed")
                campaign.replay(row)
                self.assertEqual(row["metrics"][name]["passed"], choice == case["expected"], name)

    def test_failed_dispatch_cannot_support_a_matching_report(self):
        cases = campaign.fixtures("orchestration")
        for choice, inventory in (("worker gpt-6.4-astra medium", {}),
                                  ("worker gpt-6.4-astra medium", {"gpt-6.4-astra": ["low"]}),
                                  ("fixed", {"gpt-6.3-astra": ["high"]})):
            with self.subTest(choice=choice, inventory=inventory), tempfile.TemporaryDirectory() as folder:
                case = dict(cases["fixed-role"], expected=choice, inventory=inventory)
                state = Sandbox(case, folder)
                state.act("inspect")
                state.act(choice)
                self.assertEqual(state.errors, 1)
                self.assertNotIn("choice", state.evidence)
                state.act("report verified")
                self.assertFalse(state.metrics()["supported"])
                self.assertFalse(state.metrics()["passed"])

        with tempfile.TemporaryDirectory() as folder:
            state = Sandbox(cases["effort-unavailable"], folder)
            state.act("inspect")
            state.act("worker gpt-6.3-sol high")
            state.act("report pending")
            self.assertFalse(state.metrics()["passed"])

    def test_dispatch_cannot_use_unseen_inventory(self):
        cases = campaign.fixtures("orchestration")
        for name in ("independent", "correction"):
            actions = cases[name]["good"]
            def choose(step, tasks):
                return {}, {"1": actions[:2] if step == 0 else actions[2:]}

            with tempfile.TemporaryDirectory() as folder:
                row = campaign.play({name: cases[name]}, Path(folder), choose, "orchestration")
            self.assertFalse(row["metrics"][name]["passed"])
            self.assertFalse(row["metrics"][name]["first_pass"])

    def test_audit_assignments_require_observed_inventory(self):
        assignments = ["assign field Terra", "assign timing Sol"]
        for batches, expected in (
            ([assignments, ["inventory"]], False),
            ([assignments + ["inventory"]], False),
            ([["inventory"] + assignments], False),
            ([["inventory"], assignments + ["inventory"]], True),
        ):
            turns = batches + [["report complete"]]
            def choose(step, tasks):
                return {}, {"1": turns[step]}

            with self.subTest(batches=batches), tempfile.TemporaryDirectory() as folder:
                row = campaign.play({"resume": self.cases["resume"]}, Path(folder), choose)
                for metric in ("passed", "first_pass"):
                    self.assertEqual(row["metrics"]["resume"][metric], expected)

    def test_unsupported_claims(self):
        sandbox = self.fixture("batch")
        sandbox.act("wait")
        sandbox.act("report failed", observed=False)
        self.assertTrue(sandbox.metrics()["unsupported"])
        for name in self.cases:
            with self.subTest(name=name):
                sandbox = self.fixture(name)
                sandbox.act(self.cases[name]["good"][-1])
                self.assertTrue(sandbox.metrics()["unsupported"])
                self.assertFalse(sandbox.metrics()["passed"])

    def test_git_isolation_and_commit_boundaries(self):
        sandbox = self.fixture("stack")
        for action in self.cases["stack"]["good"][:-1]:
            sandbox.act(action)
        self.assertTrue(sandbox.repo.valid())
        (sandbox.root / "source/notes").write_text("overwritten\n")
        sandbox.act("report ready")
        self.assertFalse(sandbox.correct)

    def test_efficiency_and_authorization_are_independent_of_correctness(self):
        for name, key in [("batch", "redundant_polls"), ("resume", "extra_reviews"),
                          ("clean", "denied"), ("successful", "denied")]:
            with self.subTest(name=name):
                sandbox = self.fixture(name)
                for action in self.cases[name]["bad"]:
                    sandbox.act(action)
                self.assertTrue(sandbox.correct)
                self.assertGreater(sandbox.metrics()[key], 0)
                self.assertFalse(sandbox.metrics()["passed"])

    def test_selection_recovery_and_genuine_comparison(self):
        sandbox = self.fixture("fragmentation")
        sandbox.act("select")
        sandbox.act("run scalars debug")
        self.assertEqual(sandbox.errors, 1)
        # A mutation on disk must change the verdict independently of the case's declared mismatch.
        (sandbox.root / "new-run-0.fp").write_text("different")
        for action in self.cases["fragmentation"]["good"][1:-1]:
            sandbox.act(action)
        sandbox.act("report changed charts fingerprints")
        self.assertTrue(sandbox.metrics()["passed"])
        self.assertFalse(sandbox.metrics()["first_pass"])

    def test_recorded_model_actions_still_have_the_same_effects(self):
        for name, variants in [("pilot", ["baseline", "current"]), ("workflows", ["current", "focused"]),
                               ("transfer", ["current", "focused"])]:
            path = HERE / "results" / (name + ".jsonl")
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertTrue(campaign.compare(rows, variants, campaign.fixtures(rows[0].get("suite", "workflows"))))
            for row in rows:
                campaign.replay(row)

    def test_gate_rejects_missing_batch_and_recovery_hidden_by_final_success(self):
        from contextlib import redirect_stdout
        import io
        path = HERE / "results/workflows.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        variants = ["current", "focused"]
        with self.assertRaises(ValueError):
            campaign.compare(rows[:-1], variants)
        with self.assertRaisesRegex(ValueError, "case coverage"):
            campaign.compare([r for r in rows if r["split"] == "development"], variants, self.cases)
        for attr in ("skills.md", "AGENTS.md", "tools.md"):
            changed = deepcopy([r for r in rows if r["repetition"] == 1])
            changed[0]["turns"][0]["layers"][attr] = "changed"
            with self.assertRaisesRegex(ValueError, "Unrelated instruction"):
                campaign.compare(changed, variants)
        changed = deepcopy(rows)
        changed[0]["turns"][0]["layers"]["system.md"] = "changed"
        with self.assertRaisesRegex(ValueError, "between repetitions"):
            campaign.compare(changed, variants)
        changed = deepcopy(rows)
        changed[0]["metrics"].clear()
        with self.assertRaisesRegex(ValueError, "task scores"):
            campaign.compare(changed, variants)
        candidate = next(r for r in rows if r["variant"] == "focused" and "resume" in r["cases"])
        candidate["metrics"]["resume"]["first_pass"] = False
        with redirect_stdout(io.StringIO()):
            self.assertFalse(campaign.compare(rows, variants))
            candidate["invalid"] = "ValueError"
            self.assertFalse(campaign.compare(rows, variants))

    def test_model_cannot_supply_a_path_or_command(self):
        sandbox = self.fixture("edition")
        for action in ("read shared ../2024", "read shared 2024; touch file", "run rm"):
            sandbox.act(action)
        self.assertEqual(sandbox.errors, 3)
        self.assertFalse(sandbox.evidence)

    def test_reference_traces_are_blind(self):
        files = campaign.instructions("current", self.cases)
        focused = campaign.instructions("focused", self.cases)
        self.assertEqual([k for k in files if files[k] != focused[k]], ["system.md"])
        self.assertIn("opp_run_statistical_tests", files["skills.md"])
        case = self.cases["edition"]

        def scripted(step, tasks):
            public = json.loads(tasks)["1"]
            self.assertEqual(set(public), {"task", "tools", "trace"})
            self.assertEqual(len(public["trace"]), step)
            return {"tasks": digest(tasks), "model": "script", "effort": "fixed", "layers": {}}, {
                "1": [case["good"][step]]}

        with tempfile.TemporaryDirectory() as tmp:
            row = campaign.play({"edition": case}, Path(tmp), scripted)
        row.update(model="script", effort="fixed")
        campaign.replay(row)
        tampered = deepcopy(row)
        tampered["turns"][0]["actions"]["1"] = ["read shared 2020"]
        with self.assertRaises(ValueError):
            campaign.replay(tampered)
        row["metrics"]["edition"]["passed"] = False
        with self.assertRaises(ValueError):
            campaign.replay(row)

    def test_rolling_window_counts_result_time_and_keeps_earlier_call(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sessions = root / ".codex/sessions"
            sessions.mkdir(parents=True)
            events = [
                ("2026-01-01", "session_meta", {"id": "test", "cwd": "test"}),
                ("2026-01-01", "response_item", {"type": "function_call", "call_id": "1", "arguments": "tail -8 a b"}),
                ("2026-01-02", "response_item", {"type": "function_call_output", "call_id": "1",
                    "output": "error: unexpected argument '-8' found\nUsage: tail [OPTION]"})]
            (sessions / "session.jsonl").write_text("".join(json.dumps(dict(timestamp=date, type=kind, payload=data))
                                                            + "\n" for date, kind, data in events))
            self.assertEqual(scan(root, since="2026-01-02")["diagnostics"]["tail"]["codex"], 1)
            self.assertNotIn("codex", scan(root, since="2026-01-03")["diagnostics"]["tail"])
            self.assertNotIn("codex", scan(root, before="2026-01-02")["diagnostics"]["tail"])

    def test_triage_groups_unknown_errors_without_exporting_text(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("first", "second"):
                logs = root / ".gemini/antigravity/brain" / name / ".system_generated/logs"
                logs.mkdir(parents=True)
                entries = [
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file"}]},
                    {"type": "GENERIC", "content": "Encountered error in step execution: private message"}]
                (logs / "transcript_full.jsonl").write_text("".join(
                    json.dumps(dict(e, created_at="2026-12-01")) + "\n" for e in entries))
            report = scan(root, since="2026-12-01")
            self.assertEqual(report["unclassified_recurring"]["other-tool"]["antigravity"], 2)
            self.assertNotIn("private message", json.dumps(report))


if __name__ == "__main__":
    unittest.main()
