from contextlib import chdir, redirect_stdout
import fcntl
from io import StringIO
import json
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml


SKILLS = Path(__file__).resolve().parents[2] / ".agents/skills"
UPDATE_HELPER = SKILLS / "inet-fingerprint-regression/scripts/select_update.py"


class SkillCommandsTest(unittest.TestCase):
    def test_statistical_preview_and_execution_share_scope(self):
        skill = (SKILLS / "inet-statistical-tests/SKILL.md").read_text()
        blocks = [block.split("```")[0] for block in skill.split("```bash\n")[1:]]
        stub = ("opp_run_statistical_tests() { echo \"$@\"; }\n"
                "mode=release directory_regex=folder ini_regex=file config_regex=General\n")
        output = subprocess.check_output(["bash", "-eu", "-c", stub + "\n".join(blocks[:2])], text=True)
        scope = "--load ./inet.opp -p inet -m release -w folder -i file -c General"
        self.assertEqual([scope + " --dry-run --no-build", scope], output.splitlines())

    def test_fingerprint_companions_match_limit_and_avoid_duplicate_arguments(self):
        companion_args = runpy.run_path(str(UPDATE_HELPER))["companion_args"]
        def group(limit, *members):
            return SimpleNamespace(sim_time_limit=limit, tasks=[
                SimpleNamespace(ingredients=name, fingerprint=True) for name in members])

        args = {"tplx": [], "~tNl": ["calculator"], "~tND": ["calculator", "crc"], "tyf": ["gui"]}
        groups = [group("2s", "tyf"), group("1s", "tplx", "~tND", "~tNl")]
        for ingredient, expected in (("tplx", ["calculator", "crc"]), ("~tNl", ["crc"]), ("~tND", [])):
            self.assertEqual(expected, companion_args(groups, ingredient, "1s", False, args.get))
        self.assertEqual([], companion_args(groups, "tplx", "2s", False, args.get))
        self.assertEqual(["gui"], companion_args(groups, "tplx", "2s", True, args.get))

    def test_exact_fingerprint_selection(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        config = SimpleNamespace(working_directory="example", ini_file="omnetpp.ini", config="General")

        def task(run, limit="1s", ingredient="tplx"):
            sim = SimpleNamespace(simulation_config=config, run_number=run, sim_time_limit=limit)
            return SimpleNamespace(simulation_task=sim, ingredients_list=[ingredient])

        candidates = [task(0), task("$distance==200"), task(0, "2s"), task(0, ingredient="~tND")]
        for selected in candidates:
            batch = SimpleNamespace(tasks=candidates.copy())
            output = StringIO()
            with redirect_stdout(output):
                helper["select_one"](batch, helper["task_key"](selected))
            self.assertEqual([selected], batch.tasks)
            self.assertEqual(len(candidates) + 1, len(output.getvalue().splitlines()))
        for tasks in ([], [task(0), task(0)], [task("0")]):
            with redirect_stdout(StringIO()), self.assertRaises(ValueError):
                helper["select_one"](SimpleNamespace(tasks=tasks), helper["task_key"](task(0)))

    def test_fingerprint_snapshot_requires_current_expectations(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        key = ("example", "omnetpp.ini", "General", "$distance==200", "1s", "tplx")
        entry = dict(zip(helper["FIELDS"], key), fingerprint="1234-abcd", test_result="PASS")
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "store.json"
            store.write_text(json.dumps([entry]))
            helper["check_snapshot"](store, entry, key)
            for field, stale in (("fingerprint", "0000-0000"), ("test_result", "ERROR")):
                for copy in (entry | {field: stale}, {k: v for k, v in entry.items() if k != field}):
                    with self.assertRaisesRegex(ValueError, field):
                        helper["check_snapshot"](store, copy, key)
            for rows in ([], [entry, entry]):
                store.write_text(json.dumps(rows))
                with self.assertRaisesRegex(ValueError, "one existing"):
                    helper["check_snapshot"](store, entry, key)

    def test_existing_fingerprint_update_requires_one_completed_result(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        for outcomes, status in ((["KEEP"], 0), (["UPDATE"], 0), (["ERROR"], 1), (["SKIP"], 1),
                                 (["CANCEL"], 1), (["INSERT"], 1), ([], 1), (["KEEP", "UPDATE"], 1)):
            with self.subTest(outcomes=outcomes):
                results = [SimpleNamespace(result=value) for value in outcomes]
                batch = SimpleNamespace(run=lambda: SimpleNamespace(results=results))
                self.assertEqual(status, helper["apply_update"](batch, {}))

    def test_insert_requires_absent_numeric_key_and_one_insert(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        key = ("example", "omnetpp.ini", "General", 0, "1s", "tplx")
        entry = dict(zip(helper["FIELDS"], key))
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "store.json"
            store.write_text("[]")
            helper["check_snapshot"](store, entry, key, insert=True)
            with self.assertRaisesRegex(ValueError, "numeric"):
                helper["check_snapshot"](store, entry | {"run_number": "0"},
                                         (*key[:3], "0", *key[4:]), insert=True)
            store.write_text(json.dumps([entry]))
            with self.assertRaisesRegex(ValueError, "existing"):
                helper["check_snapshot"](store, entry, key, insert=True)
        for outcome in ("INSERT", "KEEP", "UPDATE", "ERROR", "CANCEL", "SKIP"):
            batch = SimpleNamespace(run=lambda: SimpleNamespace(results=[SimpleNamespace(result=outcome)]))
            self.assertEqual(0 if outcome == "INSERT" else 1, helper["apply_update"](batch, {}, insert=True))

    def test_apply_requires_full_flag(self):
        for flag in ("--a", "--app", "--appl"):
            result = subprocess.run([sys.executable, UPDATE_HELPER, "--mode", "debug", "entry", flag],
                                    text=True, capture_output=True)
            self.assertEqual(2, result.returncode)
            self.assertIn("unrecognized arguments", result.stderr)

    def test_apply_requires_matching_preview_before_running(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        preview = helper["preview_or_apply"]
        args = SimpleNamespace(mode="debug", operation="update", apply=None)
        entry = {"ingredients": "tplx", "run_number": 0}
        options = {"append_args": ["calculator", "crc"], "cpu_time_limit": "600s"}
        batch = Mock()
        batch.run.return_value.results = [SimpleNamespace(result="UPDATE")]
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(0, preview(args, entry, batch, options, []))
        args.apply = output.getvalue().split()[-1]
        self.assertRegex(args.apply, r"^[0-9a-f]{64}$")
        for field, value in (("mode", "release"), ("operation", "insert"), ("apply", "")):
            with patch.object(args, field, value), self.assertRaisesRegex(SystemExit, "preview"):
                preview(args, entry, batch, options, [])
        for changed, settings, own in (
            (entry, options | {"append_args": ["calculator"]}, []),
            (entry, options | {"cpu_time_limit": "60s"}, []),
            (entry | {"run_number": "0"}, options, []),
            (entry, options, ["other"]),
        ):
            with self.assertRaisesRegex(SystemExit, "preview"):
                preview(args, changed, batch, settings, own)
        batch.run.assert_not_called()
        self.assertEqual(0, preview(args, entry, batch, options, []))
        batch.run.assert_called_once_with(**options)

    def test_apply_locks_store_during_snapshot_and_runner(self):
        helper = runpy.run_path(str(UPDATE_HELPER))
        main = helper["main"]
        phases = []

        def verify_lock(store, phase):
            with store.open("rb") as other:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(other, fcntl.LOCK_SH | fcntl.LOCK_NB)
            phases.append(phase)

        def snapshot(store, *args):
            verify_lock(store, "snapshot")
            helper["check_snapshot"](store, *args)

        def run(args, key, entry):
            verify_lock(helper["STORE"], "runner")
            return 0

        with tempfile.TemporaryDirectory() as directory, chdir(directory):
            store = Path("tests/fingerprint/store.json")
            store.parent.mkdir(parents=True)
            store.write_text("[]")
            key = ("example", "omnetpp.ini", "General", 0, "1s", "tplx")
            Path("entry").write_text(json.dumps(dict(zip(helper["FIELDS"], key))))
            argv = ["helper", "--mode", "debug", "--operation", "insert", "entry", "--apply", "digest"]
            with patch.object(sys, "argv", argv), patch.dict(main.__globals__, check_snapshot=snapshot,
                                                             run_selected=run):
                self.assertEqual(0, main())
            self.assertEqual(["snapshot", "runner"], phases)
            with store.open("rb") as other:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_update_command_preserves_status_and_checks_diff(self):
        skill = (SKILLS / "inet-fingerprint-regression/SKILL.md").read_text()
        command = next(block.split("```")[0] for block in skill.split("```sh\n")[1:]
                       if "--apply" in block.split("```")[0])
        for update, diff, expected in ((7, 0, 7), (0, 0, 0), (0, 3, 3), (7, 3, 7)):
            with self.subTest(update=update, diff=diff), tempfile.TemporaryDirectory() as directory:
                stub = (f"python3() {{ echo update; return {update}; }}\n"
                        f"git() {{ echo diff; return {diff}; }}\n"
                        "mode=debug entry=fixture skill_dir=. operation=update preview_sha=digest\n")
                result = subprocess.run(["sh", "-ec", stub + command], cwd=directory,
                                        text=True, capture_output=True)
                self.assertEqual(["update", "diff"], result.stdout.splitlines())
                self.assertEqual(expected, result.returncode)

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

    def test_audit_checks_declared_reviewer_requirements(self):
        renderer = SKILLS / "inet-test-conformance-audit/scripts/render_audit.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "records").mkdir()
            manifest = {"revision": "a" * 40, "scope": "fixture", "tests": ["A.test", "B.test"]}
            required = {"model": "gpt-6.2-sol", "effort": "high", "fresh_context": True}
            check = dict.fromkeys(("source", "assertion", "fixture", "requirement", "evidence", "reason"), "x")
            check["verdict"] = "Correct"

            def render(reviewer, *flags):
                (root / "audit.json").write_text(json.dumps(manifest))
                for test, actual in zip(manifest["tests"], [dict(required, context_id="one"), reviewer]):
                    record = dict(test=test, revision=manifest["revision"], reviewer=actual, checks=[check])
                    (root / f"records/{test}.json").write_text(json.dumps(record))
                return subprocess.run([sys.executable, renderer, root, *flags], text=True, capture_output=True)

            self.assertEqual(0, render("unknown", "--strict").returncode)
            manifest["reviewer_requirements"] = required
            second = dict(required, context_id="two")
            self.assertEqual(0, render(second, "--strict").returncode)
            for actual, diagnostic in (
                ("unknown", "requires model"),
                (dict(second, model="gpt-6.1-terra"), "requires model"),
                (dict(second, effort="medium"), "requires effort"),
                (dict(second, fresh_context=False), "requires fresh_context"),
                (required, "lacks a context_id"),
                (dict(second, context_id="unverified"), "lacks a context_id"),
                (dict(second, context_id=" UNKNOWN "), "lacks a context_id"),
                (dict(second, context_id="one"), "shares a context_id"),
            ):
                with self.subTest(actual=actual):
                    result = render(actual, "--strict")
                    self.assertEqual(1, result.returncode)
                    self.assertIn("B.test " + diagnostic, result.stderr)
            self.assertEqual(0, render("unknown", "--require-complete").returncode)
            self.assertIn("B.test requires model", (root / "report.md").read_text())
            manifest["reviewer_requirements"] = {"effort": "high"}
            self.assertEqual(0, render({"effort": "high"}, "--strict").returncode)
            for malformed in ({"effrot": "high"}, {"fresh_context": 1}, {"model": "unknown"},
                              {"speed": " Unverified "}, {"effort": "UNKNOWN"}, {}):
                manifest["reviewer_requirements"] = malformed
                self.assertIn("invalid reviewer", render(second, "--strict").stderr)

    def test_audit_runner_snapshot_and_speed(self):
        renderer = SKILLS / "inet-test-conformance-audit/scripts/render_audit.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "records").mkdir()
            manifest = {"revision": "a" * 40, "scope": "fixture", "tests": ["A.test"]}
            check = dict.fromkeys(("source", "assertion", "fixture", "requirement", "evidence", "reason"), "x")
            check["verdict"] = "Correct"

            def render(reviewer):
                (root / "audit.json").write_text(json.dumps(manifest))
                record = dict(test="A.test", revision=manifest["revision"], reviewer=reviewer, checks=[check])
                (root / "records/A.test.json").write_text(json.dumps(record))
                return subprocess.run([sys.executable, renderer, root, "--strict"], text=True, capture_output=True)

            pair = {"model": "gpt-6.2-sol", "effort": "persistent"}
            manifest["reviewer_requirements"] = pair
            self.assertEqual(0, render(pair).returncode)
            self.assertIn("compatibility is unverified", (root / "report.md").read_text())
            manifest["model_efforts"] = {"gpt-6.2-sol": ["high"], "gpt-6.3-astra": ["persistent"]}
            result = render(pair)
            self.assertEqual(1, result.returncode)
            self.assertIn("No model in the runner snapshot", result.stderr)
            self.assertIn("unsupported by the runner snapshot", result.stderr)
            del manifest["reviewer_requirements"]
            self.assertIn("unsupported by the runner snapshot", render(pair).stderr)
            self.assertIn("A.test recorded", (root / "report.md").read_text())
            self.assertIn("lacks model or effort", render("legacy").stderr)
            self.assertIn("lacks model or effort", render(dict(pair, effort="unverified")).stderr)
            high = dict(pair, effort="high")
            manifest["reviewer_requirements"] = {"effort": "high"}
            self.assertEqual(0, render(dict(high, speed="unverified")).returncode)
            manifest["reviewer_requirements"] = {"speed": "standard"}
            for actual in (high, dict(high, speed="unverified"), dict(high, speed="fast")):
                self.assertIn("requires speed=standard", render(actual).stderr)
            self.assertEqual(0, render(dict(high, speed="standard")).returncode)
            manifest["model_efforts"] = {"historical": ["custom"]}
            self.assertEqual(0, render(dict(model="historical", effort="custom", speed="standard")).returncode)
            for malformed in ({}, {"x": []}, {"x": "high"}, {"x": [None]},
                              {"unknown": ["unknown"]}, {" Unverified ": ["high"]},
                              {"x": ["high", " UNKNOWN "]}, {"x": ["unverified"]}):
                manifest["model_efforts"] = malformed
                self.assertIn("model_efforts", render(high).stderr)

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
