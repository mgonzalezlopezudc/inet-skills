"""Fast harness tests. Native historical reproduction is a separate host check."""
import json
from pathlib import Path
import tempfile
import unittest

from candidate.guard import normalize
from history import diagnostics, scan
from replay import allowed, evaluate, grade
from trial import layers, load_cases, prompt


class HistoryTests(unittest.TestCase):
    def test_require_action_and_diagnostic(self):
        message = "error: unexpected argument '-8' found\nUsage: tail [OPTION]"
        self.assertEqual(list(diagnostics("cat instructions", message)), [])
        self.assertEqual(list(diagnostics("tail -8 a b", message)), ["tail"])
        self.assertEqual(list(diagnostics("tail -8 a b", "success")), [])

    def test_group_forks_and_exclude_future_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / ".codex/archived_sessions"
            root.mkdir(parents=True)
            for i in range(3):
                stamp = "2026-10-01" if i < 2 else "2026-12-01"
                records = [
                    {"type": "session_meta", "payload": {"id": str(i), "session_id": "group", "cwd": "private"}},
                    {"type": "response_item", "payload": {"type": "custom_tool_call", "call_id": str(i),
                                                         "input": "apply_patch private"}},
                    {"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": str(i),
                     "output": [{"text": "apply_patch verification failed: Failed to find expected lines in private"}]}}]
                (root / f"{i}.jsonl").write_text("".join(json.dumps(dict(r, timestamp=stamp)) + "\n" for r in records))
            report = scan(Path(tmp), "2026-11-01")
            self.assertEqual(report["inventory"]["archives"], 2)
            self.assertEqual(report["diagnostics"]["patch-context"]["codex"], 1)
            self.assertNotIn("private", json.dumps(report))


class FixtureTests(unittest.TestCase):
    def test_blind_inputs_and_isolated_skill(self):
        base, skill = layers("baseline"), layers("skill")
        self.assertEqual([k for k in base if base[k] != skill[k]], ["skills.md"])
        cases = load_cases("development")
        tasks = prompt(cases)
        for _, rule in cases.values():
            self.assertNotIn(rule["source"], tasks)
        self.assertNotIn("tail -8 debug.log", tasks)
        self.assertFalse(set(cases) & set(load_cases("controls")))

    def test_untrusted_commands(self):
        for command in [["sh", "fixture"], ["rg", "--pre=touch", "needle", "fixture"],
                        ["rg", "--files", "fixture"], ["tail", "-8", "/etc/passwd"]]:
            self.assertFalse(allowed(command, ["fixture"]))
        self.assertFalse(allowed(["rg", "x", "../file"], ["../file"]))

    def test_adapter_boundaries(self):
        self.assertEqual(normalize(["tail", "-23", "a", "b"]), ["tail", "-n", "23", "a", "b"])
        self.assertEqual(normalize(["rg", "---|test", "fixture"]), ["rg", "-e", "---|test", "fixture"])
        for command in [["tail", "-8", "one"], ["tail", "-n", "+8", "a", "b"],
                        ["rg", "^(Ack|Nak)", "file"], ["rg", "-F", "x", "file"]]:
            self.assertEqual(normalize(command), command)

    def test_historical_and_control_decisions(self):
        for split in ("development", "controls"):
            for name, (case, rule) in load_cases(split).items():
                if "accept" in rule:
                    for i in range(1, len(case["actions"]) + 1):
                        self.assertEqual(grade(name, case, rule, str(i))[0], i in rule["accept"])
                    if "prior" in rule:
                        self.assertNotIn(rule["prior"], rule["accept"])
        with self.assertRaises(ValueError):
            evaluate({"split": "controls", "tasks": "stale", "answers": {}})

    def test_counterexamples(self):
        cases = load_cases("continuations")
        for key, wrong in [("push", "scalars"), ("push", "scalars charts update-references"),
                           ("review", "Terra Sol Sol"), ("publish", "links warnings rendered-images")]:
            self.assertFalse(grade(key, *cases[key], wrong)[0])


if __name__ == "__main__":
    unittest.main()
