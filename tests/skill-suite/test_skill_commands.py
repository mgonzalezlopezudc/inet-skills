import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

import yaml


SKILLS = Path(__file__).resolve().parents[2] / ".agents/skills"


class SkillCommandsTest(unittest.TestCase):
    def init_repository(self, directory):
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=directory, text=True, stderr=subprocess.STDOUT
            ).strip()

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgsign", "false")
        git("commit", "--allow-empty", "-m", "base")
        return git

    def test_blind_routing_tasks_exclude_grading_hints(self):
        suite = Path(__file__).parent
        cases = yaml.safe_load((suite / "routing-cases.yaml").read_text())["cases"]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "trial"
            subprocess.run([sys.executable, suite / "evaluations/prepare.py", "--routing", output], check=True)
            tasks = sorted((output / "cases").glob("*/TASK.md"))
            self.assertEqual(len(cases), len(tasks))
            for case, task in zip(cases, tasks):
                prompt = task.read_text()
                self.assertTrue(prompt.startswith(case["prompt"]))
                self.assertNotIn(case["id"], str(task.relative_to(output)) + prompt)
                self.assertNotIn("Skills to apply", prompt)
                for gate in case["required_gates"]:
                    self.assertNotIn(gate, prompt)

    def test_cleanup_rejects_unrelated_history_with_the_same_tree(self):
        skill = (SKILLS / "inet-branch-cleanup-simple/SKILL.md").read_text()
        with tempfile.TemporaryDirectory() as directory:
            git = self.init_repository(directory)
            base = git("rev-parse", "HEAD")
            tree = git("rev-parse", "HEAD^{tree}")
            child = git("commit-tree", tree, "-p", base, "-m", "child")
            unrelated = git("commit-tree", tree, "-m", "other root")
            self.assertEqual("", git("rev-list", "--merges", f"{base}..{unrelated}"))
            git("diff", "--exit-code", child, unrelated, "--")
            for name in ("topic_sha", "clean_sha"):
                self.assertIn(f'git merge-base --is-ancestor "$base" "${name}"', skill)
            git("merge-base", "--is-ancestor", base, child)
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                git("merge-base", "--is-ancestor", base, unrelated)
            self.assertEqual(1, failure.exception.returncode)

    def test_rebase_preserves_unchecked_topic_with_update_refs_enabled(self):
        skill = (SKILLS / "inet-branch-rebase-simple/SKILL.md").read_text()
        command = next(line for line in skill.splitlines() if line.startswith("git rebase "))
        with tempfile.TemporaryDirectory() as directory:
            git = self.init_repository(directory)
            git("config", "rebase.updateRefs", "true")
            base = git("rev-parse", "HEAD")
            git("switch", "-c", "topic")
            (Path(directory) / "topic.txt").write_text("topic")
            git("add", "topic.txt")
            git("commit", "-m", "topic")
            topic = git("rev-parse", "HEAD")
            git("switch", "main")
            git("commit", "--allow-empty", "-m", "upstream")
            main = git("rev-parse", "HEAD")
            git("switch", "-c", "copy", topic)
            refs = {"$main": main, "$base": base}
            git(*(refs.get(arg, arg) for arg in shlex.split(command)[1:]))
            self.assertEqual(topic, git("rev-parse", "topic"))
            self.assertEqual(main, git("rev-parse", "main"))
            self.assertEqual(main, git("rev-parse", "copy^"))
            self.assertEqual(git("rev-parse", "topic^{tree}"), git("rev-parse", "copy^{tree}"))

    def test_strict_audit_requires_outside_scope_assessments(self):
        renderer = SKILLS / "inet-test-conformance-audit/scripts/render_audit.py"
        with tempfile.TemporaryDirectory() as directory:
            def render(flag):
                return subprocess.run([sys.executable, renderer, directory, flag], text=True, capture_output=True)

            root = Path(directory)
            manifest = {"revision": "a" * 40, "scope": "fixture", "tests": ["A.test"]}
            (root / "audit.json").write_text(json.dumps(manifest))
            self.assertIn("pending files", render("--strict").stderr)
            check = dict.fromkeys(("source", "assertion", "fixture", "requirement", "evidence", "reason"), "x")
            check["verdict"] = "Outside standard scope"
            record = {"test": "A.test", "revision": manifest["revision"], "reviewer": "fixture", "checks": [check]}
            path = root / "records/A.test.json"
            path.parent.mkdir()
            path.write_text(json.dumps(record))
            self.assertEqual(0, render("--require-complete").returncode)
            incomplete = render("--strict")
            self.assertEqual(1, incomplete.returncode)
            self.assertIn("Missing regression assessments", incomplete.stderr)
            check["regression_review"] = dict(contract="x", correctness="Correct", usefulness="Useful",
                                              regression="x", basis="x")
            path.write_text(json.dumps(record))
            self.assertEqual(0, render("--strict").returncode)
