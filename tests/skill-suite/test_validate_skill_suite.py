from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_skill_suite.py"
SPEC = importlib.util.spec_from_file_location("validate_skill_suite", SCRIPT)
assert SPEC and SPEC.loader
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)
PACKAGE_SCRIPT = ROOT / "scripts" / "package_skill_suite.py"
PACKAGE_SPEC = importlib.util.spec_from_file_location("package_skill_suite", PACKAGE_SCRIPT)
assert PACKAGE_SPEC and PACKAGE_SPEC.loader
PACKAGER = importlib.util.module_from_spec(PACKAGE_SPEC)
PACKAGE_SPEC.loader.exec_module(PACKAGER)


class SkillSuiteValidatorTest(unittest.TestCase):
    def test_metadata_writes_require_unambiguous_mode(self):
        for flags in (["--check", "--write-metadata"], ["--write"]):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as directory:
                result = subprocess.run([sys.executable, SCRIPT, "--root", directory, *flags],
                                        capture_output=True, text=True)
                self.assertEqual(2, result.returncode, result.stderr)

    def project_from_fixture(self, temporary: Path, name: str) -> Path:
        project = temporary / "project"
        destination = project / "doc" / "project"
        shutil.copytree(ROOT / "tests" / "skill-suite" / "fixtures" / "project-guidance" / name, destination)
        return project

    def capability_manifest(self, *, optional: list[str] | None = None) -> dict:
        return {
            "project_guidance": {"entrypoint": "doc/project/README.md"},
            "skills": {
                "demo": {
                    "dependencies": [],
                    "required_tools": [],
                    "optional_tools": [],
                    "checkout_requirements": {"required": [], "optional": optional or []},
                }
            },
            "profiles": {},
        }

    def test_repository_suite_is_valid(self) -> None:
        self.assertEqual(0, VALIDATOR.main(["--root", str(ROOT), "--check"]))

    def test_optional_routes_match_named_skills(self):
        skills = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")["skills"]
        for name, spec in skills.items():
            folder = ROOT / ".agents/skills" / name
            references = {target for path in folder.rglob("*.md")
                          for target in re.findall(r"`([a-z0-9-]+)`", path.read_text())}
            optional = (references & skills.keys()) - {name} - set(spec["dependencies"])
            self.assertCountEqual(optional, spec.get("routes_to", []), name)

    def test_fixture_contracts_reject_conflicts_and_malformed_lists(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for kind in ("activation", "workflow", "routing"):
                relative = Path(f"tests/skill-suite/{kind}-cases.yaml")
                cases = VALIDATOR.load_yaml(ROOT / relative)
                case = cases["cases"][0]
                case["forbidden_skills"] = case["expected_skills"]
                if kind != "activation":
                    case["required_gates"] = "invalid"
                if kind == "routing":
                    case["forbidden_paths"] = [case["expected_path"]]
                    cases["cases"][1]["expected_skills"] = [{}]
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                (root / relative).write_text(json.dumps(cases))
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_fixtures(root, manifest, validation)
            for kind in ("activation", "workflow", "routing"):
                errors = [e for e in validation.errors if e.startswith(kind + " case ")]
                self.assertTrue(any("both requires and forbids" in e for e in errors), errors)
                if kind != "activation":
                    self.assertTrue(any("required_gates" in e for e in errors), errors)
            for field in ("forbidden_paths", "expected_skills"):
                self.assertTrue(any(field in e for e in validation.errors), validation.errors)

    def test_platform_configurations_require_valid_agent_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / ".codex/config.toml"
            path.parent.mkdir()
            for content, diagnostic in (
                ("[agents", "invalid platform configuration"),
                ("[other]", "[agents]"),
                ("[agents]\nmax_threads = 6\nmax_depth = 1\njob_max_runtime_seconds = 30", "max_threads"),
                ("[agents]\nmax_concurrent_threads_per_session = false\nmax_depth = 1\njob_max_runtime_seconds = 30", "max_concurrent_threads_per_session"),
                ("[agents]\nmax_concurrent_threads_per_session = 6\nmax_depth = 0\njob_max_runtime_seconds = 30", "max_depth"),
                ("[agents]\nmax_concurrent_threads_per_session = 6\nmax_depth = 1", "job_max_runtime_seconds"),
            ):
                with self.subTest(content=content):
                    path.write_text(content)
                    validation = VALIDATOR.Validation()
                    VALIDATOR.validate_agent_limits(path, validation)
                    self.assertTrue(any(diagnostic in e for e in validation.errors), validation.errors)

    def test_specialist_generation_and_catalog_drift(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = Path(".codex/config.toml")
            (root / config.parent).mkdir()
            shutil.copy2(ROOT / config, root / config)
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_specialists(root, manifest, validation, write_metadata=True)
            self.assertEqual([], validation.errors)
            catalog = root / "MODELS.md"
            catalog_text = catalog.read_text()
            for name, spec in manifest["specialists"].items():
                codex = spec["codex"]
                ag = spec["antigravity"]
                self.assertIn(f"{codex['family']} / {codex['effort']}", catalog_text)
                self.assertIn(f"{ag['model']} / {ag['effort']} ({ag['tier']})", catalog_text)
                self.assertTrue((root / f".codex/agents/{name}.toml").is_file())
                ag_path = root / f".agents/agents/{name}.md"
                self.assertTrue(ag_path.is_file())
                frontmatter = VALIDATOR.parse_frontmatter(ag_path)
                self.assertEqual(name, frontmatter["name"])
                self.assertEqual(ag["tier"], frontmatter["model"])
                self.assertTrue(frontmatter["subagent"])
                self.assertFalse(frontmatter["mainAgent"])
                self.assertEqual(VALIDATOR.antigravity_tools_for(spec), frontmatter["tools"])
            self.assertEqual(
                ["read_file", "run_command", "manage_task"],
                VALIDATOR.parse_frontmatter(root / ".agents/agents/inet-reviewer.md")["tools"],
            )
            self.assertEqual(
                ["read_file", "run_command", "manage_task"],
                VALIDATOR.parse_frontmatter(root / ".agents/agents/inet-simulation-detective.md")["tools"],
            )
            (root / ".codex/agents/inet-reviewer.toml").write_text("stale")
            (root / ".agents/agents/helper.md").write_text("stray")
            (root / ".agents/agents/nested").mkdir()
            catalog.write_text("stale")
            (root / ".antigravity").mkdir()
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_specialists(root, manifest, validation)
            self.assertTrue(any("specialist drift" in e for e in validation.errors), validation.errors)
            self.assertTrue(any("undeclared specialist" in e and "helper.md" in e for e in validation.errors), validation.errors)
            self.assertTrue(any("unexpected specialist directory" in e and "nested" in e for e in validation.errors), validation.errors)
            self.assertTrue(any("MODELS.md" in e for e in validation.errors), validation.errors)
            self.assertTrue(any("obsolete platform directory" in e for e in validation.errors), validation.errors)

    def test_offline_role_defaults_compare_numeric_versions(self):
        from unittest.mock import patch
        with patch.dict(VALIDATOR.CODEX_MODEL_EFFORTS, {"gpt-6.9-sol": set(), "gpt-6.10-sol": set()}):
            self.assertEqual(VALIDATOR.codex_binding({"family": "sol"}), "gpt-6.10-sol")
            self.assertEqual(VALIDATOR.codex_binding({"model": "gpt-6.9-sol"}), "gpt-6.9-sol")
            with self.assertRaises(ValueError):
                VALIDATOR.codex_binding({"family": "sol", "model": "gpt-6.9-sol"})

    def test_model_efforts_are_platform_and_model_specific(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        roles = manifest["specialists"]
        roles["inet-reviewer"]["codex"]["effort"] = "persistent"
        roles["inet-navigator"]["codex"]["effort"] = "ultra"
        roles["inet-implementer"]["codex"] = {"model": "gpt-6-luna", "effort": "max"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".codex").mkdir()
            shutil.copy2(ROOT / ".codex/config.toml", root / ".codex")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_specialists(root, manifest, validation, write_metadata=True)
            self.assertEqual([], validation.errors)
            roles["inet-reviewer"]["codex"] = {"model": "gpt-6.2-sol", "effort": "persistent"}
            roles["inet-implementer"]["codex"]["effort"] = "ultra"
            roles["inet-navigator"]["codex"] = {"model": "gpt-typo", "effort": "medium"}
            roles["inet-reviewer"]["antigravity"]["effort"] = "max"
            VALIDATOR.validate_specialists(root, manifest, validation)
            for diagnostic in ("invalid effort 'persistent' for gpt-6.2-sol",
                               "invalid effort 'ultra' for gpt-6-luna",
                               "unknown Codex model 'gpt-typo'", "invalid effort 'max' for gemini"):
                self.assertTrue(any(diagnostic in e for e in validation.errors), validation.errors)

    def test_specialist_rejects_invalid_effort_tier_tools_or_instructions(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        manifest["specialists"]["inet-wifi-specialist"]["codex"]["effort"] = "astra"
        manifest["specialists"]["inet-evidence-miner"]["antigravity"]["tier"] = "gemini-4-hydrogen"
        manifest["specialists"]["inet-navigator"]["antigravity"]["tools"] = ["read_file", "edit_file"]
        manifest["specialists"]["inet-implementer"]["developer_instructions"] = "   \n"
        validation = VALIDATOR.Validation()
        VALIDATOR.validate_specialists(ROOT, manifest, validation)
        self.assertTrue(any("invalid effort" in e for e in validation.errors), validation.errors)
        self.assertTrue(any("invalid tier" in e for e in validation.errors), validation.errors)
        self.assertTrue(any("read-only specialist cannot grant write tools" in e for e in validation.errors), validation.errors)
        self.assertTrue(any("invalid antigravity specialist inet-implementer: empty instructions" in e for e in validation.errors), validation.errors)

    def test_generated_metadata_renderer_is_stable(self) -> None:
        rendered = VALIDATOR.render_metadata(
            {
                "display_name": "Example",
                "short_description": "Short",
                "default_prompt": "Use $example.",
            }
        )
        self.assertEqual(
            'interface:\n'
            '  display_name: "Example"\n'
            '  short_description: "Short"\n'
            '  default_prompt: "Use $example."\n',
            rendered,
        )

    def test_deployment_rejects_bytecode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "skill" / "scripts" / "__pycache__"
            cache.mkdir(parents=True)
            (cache / "helper.pyc").write_bytes(b"bytecode")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_deployment_artifacts(root, validation)
            self.assertTrue(validation.errors)

    def test_package_rejects_stray_resources_and_unusable_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            for name in (".agents", ".codex", "bin", "python"):
                shutil.copytree(ROOT / name, root / name)
            shutil.copy2(ROOT / "MODELS.md", root)
            output = Path(directory) / "deployment"
            scratch = root / ".agents/skills/inet-unit-tests/scratch.log"
            scratch.write_text("local notes")
            _, errors = PACKAGER.package_profile(
                root=root, profile_name="default", output=output, project_root=None)
            self.assertTrue(any("undeclared skill file" in e and "scratch.log" in e for e in errors), errors)
            self.assertFalse(output.exists())
            scratch.unlink()
            (root / "bin/process-standards").chmod(0o644)
            _, errors = PACKAGER.package_profile(
                root=root, profile_name="default", output=output, project_root=None)
            self.assertTrue(any("not executable" in e for e in errors), errors)
            self.assertFalse(output.exists())

    def test_checkout_tools_must_be_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tool = root / "bin/fixture-suite-command"
            tool.parent.mkdir()
            tool.touch(mode=0o644)
            manifest = self.capability_manifest()
            manifest["skills"]["demo"]["required_tools"] = [tool.name]
            for mode, available in ((0o644, False), (0o755, True)):
                tool.chmod(mode)
                validation = VALIDATOR.Validation()
                VALIDATOR.validate_capabilities(root, None, manifest, validation,
                                                check_tools=True, strict_capabilities=True)
                self.assertEqual(available, not validation.errors)

    def test_results_profile_packages_only_declared_skills(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            skills, errors = PACKAGER.package_profile(
                root=ROOT,
                profile_name="results",
                output=output,
                project_root=None,
            )
            self.assertEqual([], errors)
            self.assertEqual(
                ["inet-baseline-review", "inet-chart-tests", "inet-statistical-tests", "omnetpp-result-analysis", "omnetpp-result-plotting"], skills
            )
            self.assertFalse(list(output.rglob("*.pyc")))
            self.assertFalse(list(output.rglob("__pycache__")))
            deployment = json.loads(
                (output / ".agents" / "deployment.json").read_text()
            )
            self.assertEqual("results", deployment["profile"])
            self.assertFalse((output / ".agents" / "skill-suite.yaml").exists())
            self.assertTrue(
                (output / ".agents" / "references" / "project-guidance-discovery.md").is_file()
            )
            self.assertTrue(
                (output / ".agents" / "references" / "incremental-builds.md").is_file()
            )
            self.assertTrue((output / ".agents" / "schemas" / "verification-result-v1.schema.json").is_file())

    def test_global_orchestration_is_independent_and_matches_bundle(self):
        source = ROOT / ".agents/skills/agent-orchestration"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "global"
            target.symlink_to(source)
            validation = VALIDATOR.Validation()
            VALIDATOR.check_global_orchestration(ROOT, target, validation)
            self.assertTrue(validation.errors)
            target.unlink()
            shutil.copytree(source, target)
            validation = VALIDATOR.Validation()
            VALIDATOR.check_global_orchestration(ROOT, target, validation)
            self.assertFalse(validation.errors)
            (target / "references/platform-bindings.md").unlink()
            (target / "SKILL.md").write_text("different")
            (target / "extra.md").touch()
            VALIDATOR.check_global_orchestration(ROOT, target, validation)
            self.assertEqual(len(validation.errors), 3)

    def test_specialist_packaging_is_independent_of_orchestration(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        # A standalone results profile can opt into both platforms without a coordinator.
        manifest["profiles"]["results"]["specialists"] = True
        skills = set(manifest["profiles"]["results"]["skills"])
        files = VALIDATOR.deployment_inventory(ROOT, manifest, skills, profile="results")
        for path in (".codex/agents/inet-results-analyst.toml", ".agents/agents/inet-results-analyst.md",
                     "MODELS.md", ".codex/config.toml"):
            self.assertIn(Path(path), files)
        self.assertNotIn(Path(".codex/agents/inet-reviewer.toml"), files)
        manifest["profiles"]["results"]["specialists"] = "false"
        validation = VALIDATOR.Validation()
        VALIDATOR.validate_dependencies_and_profiles(manifest, validation)
        self.assertTrue(any("results.specialists" in error for error in validation.errors))

    def test_profiles_only_register_supported_specialists(self) -> None:
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        for profile in ("core", "wifi", "history", "results", "janus", "default", "walkthrough"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                subprocess.run(["git", "init", "-q", str(root)], check=True)
                spec = manifest["skills"]["inet-80211-walkthrough-writer"]
                for relative in spec["checkout_requirements"]["required"]:
                    path = root / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                    subprocess.run(["git", "add", "-f", "--", relative], cwd=root, check=True)
                output = root / "deployment"
                skills, errors = PACKAGER.package_profile(
                    root=ROOT, profile_name=profile, output=output, project_root=root
                )
                self.assertEqual([], errors)
                if profile == "walkthrough":
                    scripts = output / ".agents/skills/inet-80211-walkthrough-writer/scripts"
                    self.assertTrue((scripts / "validate_walkthrough.py").is_file())
                    self.assertFalse((scripts / "test_validate_walkthrough.py").exists())
                if profile == "history":
                    self.assertIn("inet-pull-request-authoring", skills)
                self.assertFalse((output / ".antigravity").exists())
                for directory_name, pattern in ((".codex/agents", "*.toml"), (".agents/agents", "*.md")):
                    roles = {p.stem for p in (output / directory_name).glob(pattern)}
                    if profile in {"results", "janus"}:
                        self.assertFalse(roles)
                        self.assertFalse((output / "MODELS.md").exists())
                        self.assertFalse((output / ".codex/config.toml").exists())
                        continue
                    self.assertEqual("inet-wifi-specialist" in roles, profile in {"wifi", "default", "walkthrough"})
                    self.assertEqual("inet-results-analyst" in roles, profile in {"default", "walkthrough"})
                    self.assertIn("inet-reviewer", roles)
                    for role in roles:
                        self.assertTrue(set(manifest["specialists"][role]["dependencies"]) <= set(skills))
                    if roles and directory_name == ".codex/agents":
                        self.assertNotIn("trust_level", (output / ".codex/config.toml").read_text())

    def test_component_selection(self):
        for mode in ("full", "skills", "codex", "antigravity"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "deployment"
                _, errors = PACKAGER.package_profile(
                    root=ROOT, profile_name="default", output=output, project_root=None, components=mode)
                self.assertEqual([], errors)
                self.assertEqual((output / ".codex/config.toml").exists(), mode in ("full", "codex"))
                self.assertEqual((output / ".agents/agents").exists(), mode in ("full", "antigravity"))
                self.assertEqual((output / "MODELS.md").exists(), mode != "skills")
                self.assertTrue((output / ".agents/scripts/normalize_verification.py").is_file())
                self.assertTrue((output / ".agents/skills/agent-orchestration/references/platform-bindings.md").is_file())
                for name in ("agent-orchestration", "omnetpp-fixture-review", "omnetpp-run-checks", "simulation-conformance-review"):
                    skill = Path(".agents/skills") / name
                    for rel in ("SKILL.md", "agents/openai.yaml"):
                        packaged = output / skill / rel
                        self.assertTrue(packaged.resolve().is_relative_to(output.resolve()))
                        self.assertEqual((ROOT / skill / rel).read_bytes(), packaged.read_bytes())

    def test_packaged_standards_status_examples_work_without_installation(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            _, errors = PACKAGER.package_profile(
                root=ROOT, profile_name="wifi", output=output, project_root=None)
            self.assertEqual([], errors)
            tools = Path(directory) / "tools"
            tools.mkdir()
            (tools / "python3").symlink_to(sys.executable)
            env = dict(PATH=str(tools), standards_root=directory, pdf="80211-2024.pdf",
                       corpus=str(Path(directory) / "missing"))
            self.assertFalse((output / ".agents/skills/janus-standards").exists())
            legacy = Path(directory) / "janus"
            _, errors = PACKAGER.package_profile(root=ROOT, profile_name="janus", output=legacy, project_root=None)
            self.assertEqual([], errors)
            for name in ("ieee-standards", "flexray-standards", "etsi-its-standards", "janus-standards"):
                with self.subTest(skill=name):
                    base = legacy if name == "janus-standards" else output
                    skill = (base / ".agents/skills" / name / "SKILL.md").read_text()
                    command = next(block for block in re.findall(r"^```(?:ba)?sh\n(.*?)^```", skill, re.M | re.S)
                                   if "process-standards status" in block)
                    result = subprocess.run([shutil.which("bash"), "-euc", command], env=env,
                                            cwd=base, capture_output=True, text=True)
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertIn("corpus=missing", result.stdout)
                    self.assertIn("source_error", result.stdout)
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_deployment_artifacts(output, validation, manifest, root=ROOT)
            self.assertEqual([], validation.errors)

    def test_deployment_rejects_missing_role_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            _, errors = PACKAGER.package_profile(
                root=ROOT, profile_name="wifi", output=output, project_root=None
            )
            self.assertEqual([], errors)
            shutil.rmtree(output / ".agents/skills/inet-80211-packet-debugging")
            validation = VALIDATOR.Validation()
            manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
            VALIDATOR.validate_deployment_artifacts(output, validation, manifest, root=ROOT)
            self.assertTrue(any("inet-80211-packet-debugging/SKILL.md" in error for error in validation.errors))

    def test_inventory_detects_missing_modified_and_extra_files(self):
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            _, errors = PACKAGER.package_profile(root=ROOT, profile_name="core", output=output, project_root=None)
            self.assertEqual([], errors)
            missing = [".agents/scripts/normalize_verification.py", ".agents/schemas/verification-result-v1.schema.json",
                       ".agents/skills/inet-unit-tests/agents/openai.yaml", "bin/process-standards"]
            for name in missing:
                (output / name).unlink()
            (output / ".codex/agents/extra.toml").touch()
            (output / ".agents/agents/extra.md").touch()
            (output / "MODELS.md").write_text("stale")
            script = output / ".agents/skills/inet-test-conformance-audit/scripts/render_audit.py"
            script.chmod(script.stat().st_mode ^ 0o100)
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_deployment_artifacts(output, validation, manifest, root=ROOT)
            for name in [*missing, "extra.toml", "extra.md", "MODELS.md", "render_audit.py"]:
                self.assertTrue(any(name in error for error in validation.errors), name)

    def test_walkthrough_rejects_directories_and_untracked_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            base = root / "examples/ieee80211/analysis"
            (base / "wifi_analysis.py").mkdir(parents=True)
            (base / "README.md").touch()
            _, errors = PACKAGER.package_profile(root=ROOT, profile_name="walkthrough",
                                                 output=root / "deployment", project_root=root)
            self.assertTrue(any("missing required file" in e and "wifi_analysis.py" in e for e in errors))
            self.assertTrue(any("not tracked" in e and "README.md" in e for e in errors))

    def test_selected_capabilities_exclude_other_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self.project_from_fixture(Path(directory), "reorganized")
            manifest = self.capability_manifest()
            manifest["skills"]["unused"] = {
                "checkout_requirements": {"required": ["absent"]}, "required_tools": ["absent-tool"]
            }
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_capabilities(ROOT, project, manifest, validation, check_tools=True,
                                            strict_capabilities=True, selected={"demo"})
            self.assertEqual([], validation.errors)
            self.assertEqual([], validation.warnings)

    def test_specialist_requires_named_skills(self) -> None:
        manifest = VALIDATOR.load_yaml(ROOT / ".agents/skill-suite.yaml")
        manifest["specialists"]["inet-results-analyst"]["dependencies"].remove("omnetpp-result-analysis")
        validation = VALIDATOR.Validation()
        VALIDATOR.validate_specialists(ROOT, manifest, validation)
        self.assertTrue(any("omits required skill omnetpp-result-analysis" in e for e in validation.errors))

    def test_default_profile_excludes_unavailable_walkthrough(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            skills, errors = PACKAGER.package_profile(
                root=ROOT,
                profile_name="default",
                output=output,
                project_root=None,
            )
            self.assertEqual([], errors)
            self.assertNotIn("inet-80211-walkthrough-writer", skills)
            self.assertFalse(
                (output / ".agents" / "skills" / "inet-80211-walkthrough-writer").exists()
            )
            self.assertTrue((output / "MODELS.md").is_file())
            self.assertTrue((output / ".codex" / "agents" / "inet-reviewer.toml").is_file())
            self.assertTrue((output / ".agents" / "agents" / "inet-reviewer.md").is_file())
            self.assertFalse((output / ".antigravity").exists())

    def test_walkthrough_profile_fails_closed_without_project_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            skills, errors = PACKAGER.package_profile(
                root=ROOT,
                profile_name="walkthrough",
                output=output,
                project_root=None,
            )
            self.assertEqual([], skills)
            self.assertTrue(any("--project-root is required" in error for error in errors))
            self.assertFalse(output.exists())

    def test_walkthrough_profile_checks_missing_capabilities(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deployment"
            skills, errors = PACKAGER.package_profile(
                root=ROOT,
                profile_name="walkthrough",
                output=output,
                project_root=self.project_from_fixture(Path(directory), "reorganized"),
            )
            self.assertEqual([], skills)
            self.assertTrue(any("wifi_analysis.py" in error for error in errors))
            self.assertFalse(output.exists())

    def test_reorganized_guidance_without_markers_is_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            project = self.project_from_fixture(temporary, "reorganized")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_capabilities(
                ROOT, project, self.capability_manifest(), validation,
                check_tools=False, strict_capabilities=True,
            )
            self.assertEqual([], validation.errors)
            workflow_text = (project / "doc" / "project" / "guidance" / "workflow.md").read_text()
            self.assertIn("MODE=sanitize", workflow_text)
            self.assertIn("tools/check-current-policy", workflow_text)
            self.assertNotIn("TR-FOCUSED-EVIDENCE", workflow_text)

    def test_optional_domain_capability_is_reported_without_invalidating_suite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            project = self.project_from_fixture(temporary, "optional-domain")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_capabilities(
                ROOT, project,
                self.capability_manifest(optional=["domain-guidance.md"]),
                validation, check_tools=False, strict_capabilities=True,
            )
            self.assertEqual([], validation.errors)
            self.assertTrue(any("optional capability unavailable" in warning for warning in validation.warnings))

    def test_missing_project_entrypoint_is_a_required_guidance_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_capabilities(
                ROOT, Path(directory), self.capability_manifest(), validation,
                check_tools=False, strict_capabilities=False,
            )
            self.assertTrue(any("missing project guidance entrypoint" in error for error in validation.errors))

    def guidance_source(self, root: Path, instructions: str) -> dict:
        resource = root / VALIDATOR.PROJECT_GUIDANCE_RESOURCE
        resource.parent.mkdir(parents=True)
        resource.write_text("Read the active checkout's `doc/project/README.md`.\n")
        skill = root / ".agents" / "skills" / "demo" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(instructions)
        return {
            "project_guidance": {"entrypoint": "doc/project/README.md"},
            "shared_resources": [VALIDATOR.PROJECT_GUIDANCE_RESOURCE],
            "skills": {"demo": {"dependencies": []}},
        }

    def test_internal_project_path_is_rejected_in_skill_instructions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.guidance_source(root, "Use `doc/project/rules/old-build.md`.\n")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_project_guidance(root, manifest, validation)
            self.assertTrue(any("fixed internal project document path" in error for error in validation.errors))

    def test_project_entrypoint_and_task_terms_are_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.guidance_source(
                root, "Read `doc/project/README.md`. Search `doc/project/` for the plan procedure.\n"
            )
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_project_guidance(root, manifest, validation)
            self.assertEqual([], validation.errors)

    def test_internal_project_path_is_rejected_in_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.guidance_source(root, "Read the current project map.\n")
            (root / ".agents" / "skill-suite.yaml").write_text(
                "checkout_requirements:\n  required: [doc/project/rule/testing.md]\n"
            )
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_project_guidance(root, manifest, validation)
            self.assertTrue(any("fixed internal project document path" in error for error in validation.errors))

    def test_discovery_procedure_must_be_packaged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.guidance_source(root, "Read the current project map.\n")
            manifest["shared_resources"] = []
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_project_guidance(root, manifest, validation)
            self.assertTrue(any("must package" in error for error in validation.errors))

    def test_shared_guidance_broken_link_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.guidance_source(root, "Read the current project map.\n")
            (root / VALIDATOR.PROJECT_GUIDANCE_RESOURCE).write_text("Read [missing](missing.md).\n")
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_references(root, manifest, validation)
            self.assertTrue(any("broken Markdown reference" in error for error in validation.errors))

    def test_policy_relocation_and_mode_change_do_not_change_package(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            project = self.project_from_fixture(temporary, "reorganized")
            first = temporary / "first"
            second = temporary / "second"
            _, errors = PACKAGER.package_profile(
                root=ROOT, profile_name="results", output=first, project_root=project,
            )
            self.assertEqual([], errors)

            guidance = project / "doc" / "project"
            shutil.rmtree(guidance)
            guidance.mkdir()
            (guidance / "README.md").write_text("Use [current policy](new-policy.md).\n")
            (guidance / "new-policy.md").write_text(
                "Verification uses release mode through `tools/new-check --mode release`.\n"
            )
            validation = VALIDATOR.Validation()
            VALIDATOR.validate_capabilities(
                ROOT, project, self.capability_manifest(), validation,
                check_tools=False, strict_capabilities=True,
            )
            self.assertEqual([], validation.errors)
            _, errors = PACKAGER.package_profile(
                root=ROOT, profile_name="results", output=second, project_root=project,
            )
            self.assertEqual([], errors)
            first_files = {path.relative_to(first): path.read_bytes() for path in first.rglob("*") if path.is_file()}
            second_files = {path.relative_to(second): path.read_bytes() for path in second.rglob("*") if path.is_file()}
            self.assertEqual(first_files, second_files)
            self.assertFalse((second / "doc" / "project").exists())

    def test_dependency_cycle_is_rejected(self) -> None:
        manifest = {
            "skills": {
                "a": {"dependencies": ["b"]},
                "b": {"dependencies": ["a"]},
            }
        }
        validation = VALIDATOR.Validation()
        VALIDATOR.validate_dependency_cycles(manifest, validation)
        self.assertTrue(any("skill dependency cycle" in error for error in validation.errors))

    def test_missing_declared_verification_fixture_is_rejected(self) -> None:
        manifest = VALIDATOR.load_yaml(ROOT / ".agents" / "skill-suite.yaml")
        manifest["verification_results"]["required_fixtures"]["unit"].append("missing.log")
        validation = VALIDATOR.Validation()
        VALIDATOR.validate_verification_support(ROOT, manifest, validation)
        self.assertTrue(any("missing verification fixture" in error for error in validation.errors))


if __name__ == "__main__":
    unittest.main()
