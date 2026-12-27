#!/usr/bin/env python3
"""Validate the INET skill suite manifest, metadata, references, and fixtures."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import yaml


FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
REQUIRED_WORKFLOW_AREAS = {
    "authoring",
    "review",
    "debugging",
    "results",
    "regression",
    "branch-cleanup",
    "branch-rebase",
}
GENERATED_KEYS = ("display_name", "short_description", "default_prompt")
CHECKOUT_REQUIREMENT_KEYS = ("required", "optional")
PROJECT_GUIDANCE_RESOURCE = ".agents/references/project-guidance-discovery.md"
PROJECT_DOCUMENT_RE = re.compile(r"\bdoc/project/([\w./-]+)")


class Validation:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def is_safe_relative_path(value: str) -> bool:
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts


def load_yaml(path: Path) -> dict:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read YAML {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected a YAML mapping in {path}")
    return value


def parse_frontmatter_text(text: str, label: str) -> tuple[dict, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError(f"missing YAML frontmatter in {label}")
    try:
        value = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML frontmatter in {label}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"frontmatter must be a mapping in {label}")
    return value, text[match.end():]


def parse_frontmatter(path: Path) -> dict:
    return parse_frontmatter_text(path.read_text(encoding="utf-8"), str(path))[0]


def render_metadata(metadata: dict) -> str:
    lines = ["interface:"]
    for key in GENERATED_KEYS:
        value = metadata.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"metadata.{key} must be a non-empty string")
        lines.append(f"  {key}: {json.dumps(value, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def generated_metadata_paths(root: Path, manifest: dict, skill: str) -> list[Path]:
    targets = manifest.get("generated_metadata", {}).get("targets", [])
    return [root / ".agents" / "skills" / skill / target for target in targets]


PLATFORMS = ("codex", "antigravity")
ANTIGRAVITY_EFFORTS = frozenset({"low", "medium", "high", "xhigh"})
# Offline snapshot of the Codex runner's model and effort choices.
CODEX_LUNA_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
CODEX_STANDARD_EFFORTS = CODEX_LUNA_EFFORTS | {"ultra"}
CODEX_MODEL_EFFORTS = {
    "gpt-6.3-astra": CODEX_STANDARD_EFFORTS | {"persistent"},
    "gpt-6.2-sol": CODEX_STANDARD_EFFORTS,
    "gpt-6.2-astra": CODEX_STANDARD_EFFORTS,
    "gpt-6.1-terra": CODEX_STANDARD_EFFORTS,
    "gpt-6.1-sol": CODEX_STANDARD_EFFORTS,
    "gpt-6-astra": CODEX_STANDARD_EFFORTS,
    "gpt-6-sol": CODEX_STANDARD_EFFORTS,
    "gpt-6-luna": CODEX_LUNA_EFFORTS,
    "gpt-5.6-luna": CODEX_LUNA_EFFORTS,
}
ANTIGRAVITY_TIERS = frozenset({"inherit", "flash_lite", "flash", "pro"})
ANTIGRAVITY_ALLOWED_TOOLS = frozenset(
    {"read_file", "edit_file", "write_file", "run_command", "manage_task", "search_web"}
)
ANTIGRAVITY_WRITE_TOOLS = frozenset({"edit_file", "write_file"})
ANTIGRAVITY_TOOLS = {
    "read-only": ["read_file", "run_command", "manage_task"],
    "workspace-write": ["read_file", "edit_file", "write_file", "run_command", "manage_task"],
}
GENERATED_MD_BANNER = "<!-- Generated from .agents/skill-suite.yaml by --write-metadata -->"


def antigravity_tools_for(spec: dict) -> list[str]:
    binding = spec["antigravity"]
    sandbox_mode = spec["sandbox_mode"]
    tools = binding.get("tools", ANTIGRAVITY_TOOLS[sandbox_mode])
    if (
        not isinstance(tools, list)
        or not tools
        or any(not isinstance(tool, str) or tool not in ANTIGRAVITY_ALLOWED_TOOLS for tool in tools)
        or len(set(tools)) != len(tools)
    ):
        raise ValueError(f"invalid tools {tools!r}")
    if sandbox_mode == "read-only" and (set(tools) & ANTIGRAVITY_WRITE_TOOLS):
        raise ValueError("read-only specialist cannot grant write tools")
    return tools


def specialist_path(platform: str, name: str) -> Path:
    if platform == "codex":
        return Path(f".codex/agents/{name}.toml")
    if platform == "antigravity":
        return Path(f".agents/agents/{name}.md")
    raise ValueError(f"unknown platform: {platform}")


def specialist_files(manifest: dict, skills: set[str]) -> set[Path]:
    return {
        specialist_path(platform, name)
        for name, spec in manifest["specialists"].items()
        if set(spec["dependencies"]) <= skills
        for platform in PLATFORMS
    }


def codex_binding(binding: dict) -> str:
    """Resolve a concrete TOML default offline. Dispatch checks the live inventory."""
    if "family" not in binding:
        return binding.get("model")
    family = binding["family"]
    if "model" in binding or not isinstance(family, str) or not family:
        raise ValueError("specify one Codex family or pinned model")
    matches = [model for model in CODEX_MODEL_EFFORTS if model.endswith("-" + family)]
    if not matches:
        raise ValueError(f"unknown Codex family {family!r}")
    return max(matches, key=lambda model: tuple(map(int, model.split("-")[1].split("."))))


def render_specialist(name: str, spec: dict, platform: str) -> str:
    binding = spec[platform]
    quote = json.dumps
    instructions = spec["developer_instructions"].strip()
    if platform == "codex":
        return (
            "# Generated from .agents/skill-suite.yaml by --write-metadata\n"
            f'name = {quote(name)}\n'
            f'description = {quote(spec["description"])}\n'
            f'developer_instructions = \'\'\'\n{instructions}\n\'\'\'\n'
            f'nickname_candidates = {quote(spec["nickname_candidates"])}\n'
            f'model = {quote(codex_binding(binding))}\n'
            f'model_reasoning_effort = {quote(binding["effort"])}\n'
            f'sandbox_mode = {quote(spec["sandbox_mode"])}\n'
        )
    if platform == "antigravity":
        tools = antigravity_tools_for(spec)
        tool_lines = "\n".join(f"  - {tool}" for tool in tools)
        return (
            "---\n"
            f"name: {name}\n"
            f'description: {quote(spec["description"], ensure_ascii=False)}\n'
            "subagent: true\n"
            "mainAgent: false\n"
            f'model: {binding["tier"]}\n'
            "commandExecutionPolicy: sandbox\n"
            "tools:\n"
            f"{tool_lines}\n"
            "---\n"
            f"{GENERATED_MD_BANNER}\n"
            "\n"
            f"{instructions}\n"
        )
    raise ValueError(f"unknown platform: {platform}")


def render_models(roles: dict) -> str:
    lines = [
        "# Specialist defaults",
        "",
        "<!-- Generated from .agents/skill-suite.yaml by --write-metadata -->",
        "The parent model is selected independently. Resolve each Codex family against the live "
        "model list through `agent-orchestration`. Generated TOML files use concrete defaults from "
        "the offline inventory. Honor explicit version requirements.",
        "",
        "Profiles that enable specialists include each role whose required skills are present. "
        "Check the active runner for available roles and supported settings.",
        "",
        "For authorized escalation, prefer Sol High for unresolved Terra implementation questions, "
        "then Astra Medium for complex regressions. Reserve Astra High and then XHigh for remaining "
        "consequential ambiguity. For explicit Antigravity model selection, reserve gemini-4-neon "
        "at xhigh or gemini-4-carbon for unresolved review, diagnosis or standards conflicts.",
        "",
        "| Specialist | Codex | Antigravity (model / effort, subagent tier) |",
        "| --- | --- | --- |",
    ]
    for name, spec in roles.items():
        codex = spec["codex"]
        ag = spec["antigravity"]
        cells = [
            f"{codex.get('family', codex.get('model'))} / {codex['effort']}",
            f"{ag['model']} / {ag['effort']} ({ag['tier']})",
        ]
        lines.append("| " + " | ".join([name, *cells]) + " |")
    return "\n".join(lines) + "\n"


def validate_agent_limits(path: Path, validation: Validation) -> None:
    try:
        agents = tomllib.loads(path.read_text(encoding="utf-8")).get("agents")
    except (OSError, ValueError) as error:
        validation.error(f"invalid platform configuration {path}: {error}")
        return
    if not isinstance(agents, dict):
        validation.error(f"{path} requires an [agents] table")
        return
    if "max_threads" in agents:
        validation.error(f"{path}: replace agents.max_threads with agents.max_concurrent_threads_per_session")
    for key in ("max_concurrent_threads_per_session", "max_depth", "job_max_runtime_seconds"):
        value = agents.get(key)
        if type(value) is not int or value < 1:
            validation.error(f"{path}: agents.{key} must be a positive integer")
    if "interrupt_message" in agents and not isinstance(agents["interrupt_message"], bool):
        validation.error(f"{path}: agents.interrupt_message must be boolean")


def validate_specialists(root: Path, manifest: dict, validation: Validation, *, write_metadata=False) -> None:
    roles = manifest.get("specialists")
    if not isinstance(roles, dict) or not roles:
        validation.error("manifest.specialists must be a nonempty mapping")
        return
    if not isinstance(manifest.get("skills"), dict):
        validation.error("specialist validation requires a skills mapping")
        return
    skills = set(manifest["skills"])
    roles_valid = True
    for name, spec in roles.items():
        if not re.fullmatch(r"inet-[a-z0-9-]+", str(name)) or not isinstance(spec, dict):
            validation.error(f"invalid specialist: {name}")
            roles_valid = False
            continue
        deps = spec.get("dependencies")
        if not isinstance(deps, list) or not all(isinstance(d, str) and d in skills for d in deps):
            validation.error(f"invalid specialist dependencies: {name}")
            roles_valid = False
            continue
        sandbox_mode = spec.get("sandbox_mode")
        if sandbox_mode not in ANTIGRAVITY_TOOLS:
            validation.error(f"invalid specialist sandbox_mode for {name}: {sandbox_mode!r}")
            roles_valid = False
            continue
        mentioned = set(re.findall(r"`((?:inet-|omnetpp-|ieee)[a-z0-9-]+)`", str(spec.get("developer_instructions", ""))))
        for unknown in sorted(mentioned - skills - roles.keys()):
            validation.error(f"{name} names unknown skill or role {unknown}")
        for missing in sorted((mentioned & skills) - set(deps)):
            validation.error(f"{name} omits required skill {missing}")
        for platform in PLATFORMS:
            path = root / specialist_path(platform, name)
            try:
                binding = spec[platform]
                if not isinstance(binding, dict):
                    raise ValueError("binding must be a mapping")
                model = codex_binding(binding) if platform == "codex" else binding.get("model")
                effort = binding.get("effort")
                if not isinstance(model, str) or not model.strip():
                    raise ValueError("invalid model")
                if platform == "codex" and model not in CODEX_MODEL_EFFORTS:
                    raise ValueError(f"unknown Codex model {model!r}")
                efforts = CODEX_MODEL_EFFORTS[model] if platform == "codex" else ANTIGRAVITY_EFFORTS
                if not isinstance(effort, str) or effort not in efforts:
                    raise ValueError(f"invalid effort {effort!r} for {model}")
                if platform == "antigravity" and binding.get("tier") not in ANTIGRAVITY_TIERS:
                    raise ValueError(f"invalid tier {binding.get('tier')!r}")
                content = render_specialist(name, spec, platform)
                if platform == "codex":
                    parsed = tomllib.loads(content)
                    for field in ("description", "developer_instructions", "model", "model_reasoning_effort", "sandbox_mode"):
                        if not isinstance(parsed[field], str) or not parsed[field].strip():
                            raise ValueError(f"invalid {field}")
                else:
                    frontmatter, body = parse_frontmatter_text(content, str(path))
                    if frontmatter.get("name") != name:
                        raise ValueError("invalid name")
                    if not isinstance(frontmatter.get("description"), str) or not frontmatter["description"].strip():
                        raise ValueError("invalid description")
                    if frontmatter.get("subagent") is not True or frontmatter.get("mainAgent") is not False:
                        raise ValueError("invalid subagent/mainAgent flags")
                    if frontmatter.get("model") not in ANTIGRAVITY_TIERS:
                        raise ValueError("invalid tier")
                    if frontmatter.get("commandExecutionPolicy") != "sandbox":
                        raise ValueError("invalid commandExecutionPolicy")
                    expected_tools = antigravity_tools_for(spec)
                    if frontmatter.get("tools") != expected_tools:
                        raise ValueError("invalid tools")
                    body_instructions = body.lstrip().removeprefix(GENERATED_MD_BANNER).strip()
                    if not body_instructions:
                        raise ValueError("empty instructions")
            except (KeyError, TypeError, AttributeError, ValueError) as error:
                validation.error(f"invalid {platform} specialist {name}: {error}")
                roles_valid = False
                continue
            if write_metadata:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            elif not path.is_file() or path.read_text(encoding="utf-8") != content:
                validation.error(f"specialist drift: {path} (run --write-metadata)")
    validate_agent_limits(root / ".codex/config.toml", validation)
    expected_paths = {
        "codex": {root / specialist_path("codex", name) for name in roles},
        "antigravity": {root / specialist_path("antigravity", name) for name in roles},
    }
    for platform, directory in (("codex", root / ".codex/agents"), ("antigravity", root / ".agents/agents")):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_dir():
                validation.error(f"unexpected specialist directory: {path}")
            elif path not in expected_paths[platform]:
                validation.error(f"undeclared specialist: {path}")
    if (root / ".antigravity").exists():
        validation.error(
            f"obsolete platform directory {root / '.antigravity'}; Antigravity custom agents belong in .agents/agents/*.md"
        )
    if roles_valid:
        catalog = root / "MODELS.md"
        content = render_models(roles)
        if write_metadata:
            catalog.write_text(content, encoding="utf-8")
        elif not catalog.is_file() or catalog.read_text(encoding="utf-8") != content:
            validation.error("MODELS.md differs from specialist bindings (run --write-metadata)")


def validate_project_guidance(root: Path, manifest: dict, validation: Validation) -> None:
    """Validate the one stable project input without asserting internal document details."""
    if "project_compatibility" in manifest:
        validation.error(
            "manifest.project_compatibility is obsolete; use project_guidance.entrypoint"
        )
    guidance = manifest.get("project_guidance")
    if not isinstance(guidance, dict):
        validation.error("manifest.project_guidance must be a mapping")
        return
    entrypoint = guidance.get("entrypoint")
    if entrypoint != "doc/project/README.md":
        validation.error(
            "manifest.project_guidance.entrypoint must be the stable "
            "doc/project/README.md entry point"
        )
    resources = manifest.get("shared_resources", [])
    if not isinstance(resources, list):
        validation.error("manifest.shared_resources must be a list")
        return
    if PROJECT_GUIDANCE_RESOURCE not in resources:
        validation.error("shared_resources must package the project guidance discovery procedure")
    for relative in resources:
        if not isinstance(relative, str) or not relative or not is_safe_relative_path(relative):
            validation.error(f"shared resource path is invalid: {relative!r}")
        elif not (root / relative).is_file():
            validation.error(f"shared resource does not resolve: {relative!r}")

    instruction_files = set((root / ".agents" / "skills").rglob("*.md"))
    instruction_files.update(
        root / relative
        for relative in resources
        if isinstance(relative, str) and is_safe_relative_path(relative)
        and (root / relative).is_file() and Path(relative).suffix == ".md"
    )
    manifest_file = root / ".agents" / "skill-suite.yaml"
    if manifest_file.is_file():
        instruction_files.add(manifest_file)
    for source in sorted(instruction_files):
        for match in PROJECT_DOCUMENT_RE.finditer(source.read_text(encoding="utf-8")):
            relative = match.group(1).rstrip(".")
            if relative != "README.md":
                validation.error(
                    f"fixed internal project document path: {source.relative_to(root)} -> "
                    f"doc/project/{relative}; discover it through the project entrypoint"
                )


def validate_frontmatter_and_metadata(
    root: Path, manifest: dict, validation: Validation, *, write_metadata: bool
) -> None:
    declared = manifest.get("skills")
    if not isinstance(declared, dict) or not declared:
        validation.error("manifest.skills must be a non-empty mapping")
        return

    skills_root = root / ".agents" / "skills"
    if not skills_root.is_dir():
        validation.error(f"missing skills directory: {skills_root.relative_to(root)}")
        return
    actual = {path.name for path in skills_root.iterdir() if path.is_dir()}
    declared_names = set(declared)
    for name in sorted(actual - declared_names):
        validation.error(f"orphan skill directory not declared in manifest: {name}")
    for name in sorted(declared_names - actual):
        validation.error(f"manifest skill has no directory: {name}")

    for name, spec in sorted(declared.items()):
        if not isinstance(spec, dict):
            validation.error(f"skills.{name} must be a mapping")
            continue
        skill_file = skills_root / name / "SKILL.md"
        if not skill_file.is_file():
            validation.error(f"missing skill entrypoint: {skill_file.relative_to(root)}")
            continue
        try:
            frontmatter = parse_frontmatter(skill_file)
        except ValueError as exc:
            validation.error(str(exc))
            continue
        if frontmatter.get("name") != name:
            validation.error(
                f"{skill_file.relative_to(root)} frontmatter name is "
                f"{frontmatter.get('name')!r}, expected {name!r}"
            )
        description = frontmatter.get("description")
        if not isinstance(description, str) or not description.strip():
            validation.error(f"{skill_file.relative_to(root)} has no non-empty description")
        elif len(description) > 600:
            validation.warn(f"{skill_file.relative_to(root)} description is unusually long")

        dependencies = spec.get("dependencies")
        tools = spec.get("required_tools")
        optional_tools = spec.get("optional_tools", [])
        checkout = spec.get("checkout_requirements")
        if not isinstance(spec.get("requires_tracked_files", False), bool):
            validation.error(f"skills.{name}.requires_tracked_files must be boolean")
        deployment_files = spec.get("deployment_files", [])
        if not isinstance(dependencies, list):
            validation.error(f"skills.{name}.dependencies must be a list")
        elif any(not isinstance(item, str) or not item for item in dependencies):
            validation.error(f"skills.{name}.dependencies must contain non-empty strings")
        if not isinstance(tools, list):
            validation.error(f"skills.{name}.required_tools must be a list")
        elif any(not isinstance(item, str) or not item for item in tools):
            validation.error(f"skills.{name}.required_tools must contain non-empty strings")
        if not isinstance(optional_tools, list):
            validation.error(f"skills.{name}.optional_tools must be a list")
        elif any(not isinstance(item, str) or not item for item in optional_tools):
            validation.error(f"skills.{name}.optional_tools must contain non-empty strings")
        if "required_checkout_files" in spec:
            validation.error(
                f"skills.{name}.required_checkout_files is obsolete; use "
                "checkout_requirements.required/optional"
            )
        if not isinstance(checkout, dict):
            validation.error(f"skills.{name}.checkout_requirements must be a mapping")
        else:
            unknown = set(checkout) - set(CHECKOUT_REQUIREMENT_KEYS)
            if unknown:
                validation.error(
                    f"skills.{name}.checkout_requirements has unknown keys: {sorted(unknown)}"
                )
            for key in CHECKOUT_REQUIREMENT_KEYS:
                values = checkout.get(key)
                if not isinstance(values, list):
                    validation.error(
                        f"skills.{name}.checkout_requirements.{key} must be a list"
                    )
                elif any(
                    not isinstance(item, str) or not item or not is_safe_relative_path(item)
                    for item in values
                ):
                    validation.error(
                        f"skills.{name}.checkout_requirements.{key} must contain safe relative paths"
                    )
        if not isinstance(deployment_files, list):
            validation.error(f"skills.{name}.deployment_files must be a list when present")
        else:
            for relative in deployment_files:
                if (
                    not isinstance(relative, str)
                    or not is_safe_relative_path(relative)
                    or not (root / relative).is_file()
                ):
                    validation.error(
                        f"skills.{name}.deployment_files does not resolve: {relative!r}"
                    )
                elif Path(relative).parts[0] == "bin" and not os.access(root / relative, os.X_OK):
                    validation.error(f"packaged command is not executable: {relative}")

        resources = spec.get("resources", [])
        if not isinstance(resources, list) or any(
            not isinstance(item, str) or not item or not is_safe_relative_path(item) for item in resources
        ):
            validation.error(f"skills.{name}.resources must list skill-relative files")
            continue
        for item in resources:
            if not (skill_file.parent / item).is_file():
                validation.error(f"missing skill resource: {name}/{item}")
        allowed = skill_files(root, manifest, name)
        for item in skill_file.parent.rglob("*"):
            if "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            if not item.is_dir() and item.relative_to(root) not in allowed:
                validation.error(f"undeclared skill file: {item.relative_to(root)}")

        try:
            expected = render_metadata(spec.get("metadata", {}))
        except ValueError as exc:
            validation.error(f"skills.{name}.{exc}")
            continue
        for target in generated_metadata_paths(root, manifest, name):
            if write_metadata:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(expected, encoding="utf-8")
            elif not target.is_file():
                validation.error(f"missing generated metadata: {target.relative_to(root)}")
            elif target.read_text(encoding="utf-8") != expected:
                validation.error(
                    f"generated metadata drift: {target.relative_to(root)} "
                    "(run with --write-metadata)"
                )


def markdown_target(source: Path, raw_target: str) -> Path | None:
    target = raw_target.strip().split(maxsplit=1)[0].strip("<>")
    target = unquote(target).split("#", 1)[0]
    if not target or target.startswith(("http://", "https://", "mailto:")):
        return None
    candidate = Path(target)
    if candidate.is_absolute():
        return candidate.resolve()
    return (source.parent / candidate).resolve()


def validate_references(root: Path, manifest: dict, validation: Validation) -> None:
    skills_root = root / ".agents" / "skills"
    markdown_files = set(skills_root.rglob("*.md"))
    agents_root = root / ".agents" / "agents"
    if agents_root.is_dir():
        markdown_files.update(agents_root.glob("*.md"))
    shared_resources = manifest.get("shared_resources", [])
    if not isinstance(shared_resources, list):
        shared_resources = []
    markdown_files.update(
        root / relative
        for relative in shared_resources
        if isinstance(relative, str) and is_safe_relative_path(relative)
        and (root / relative).is_file() and Path(relative).suffix == ".md"
    )
    inbound: defaultdict[Path, list[Path]] = defaultdict(list)
    inferred_dependencies: defaultdict[str, set[str]] = defaultdict(set)
    skill_names = set(manifest.get("skills", {}))

    for source in sorted(markdown_files):
        try:
            source_skill = source.relative_to(skills_root).parts[0]
        except ValueError:
            source_skill = None
        text = source.read_text(encoding="utf-8")
        for raw_target in MARKDOWN_LINK_RE.findall(text):
            target = markdown_target(source, raw_target)
            if target is None:
                continue
            if not target.exists():
                validation.error(
                    f"broken Markdown reference: {source.relative_to(root)} -> {raw_target}"
                )
                continue
            inbound[target].append(source)
            try:
                target_parts = target.relative_to(skills_root.resolve()).parts
            except ValueError:
                continue
            if (
                source_skill and target_parts and target_parts[0] in skill_names
                and target_parts[0] != source_skill
            ):
                inferred_dependencies[source_skill].add(target_parts[0])

    exceptions = {}
    for item in manifest.get("reference_exceptions", []):
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            validation.error("every reference_exceptions item needs path and reason")
            continue
        if not isinstance(item.get("reason"), str) or not item["reason"].strip():
            validation.error(f"reference exception has no reason: {item.get('path')}")
        exceptions[(root / item["path"]).resolve()] = item.get("reason", "")

    reference_files = {path.resolve() for path in skills_root.glob("*/references/**/*") if path.is_file()}
    orphans = reference_files - set(inbound)
    for path in sorted(orphans):
        if path not in exceptions:
            validation.error(f"orphan reference with no inbound Markdown link: {path.relative_to(root)}")
    for path in sorted(exceptions):
        if not path.exists():
            validation.error(f"reference exception points to missing file: {path.relative_to(root)}")
        elif path not in orphans:
            validation.error(f"stale reference exception is no longer orphaned: {path.relative_to(root)}")

    for skill, inferred in sorted(inferred_dependencies.items()):
        declared = set(manifest["skills"][skill].get("dependencies", []))
        for missing in sorted(inferred - declared):
            validation.error(
                f"skills.{skill}.dependencies omits linked skill {missing}"
            )


def expand_profile(name: str, profiles: dict, validation: Validation, stack: tuple[str, ...] = ()) -> set[str]:
    if name in stack:
        validation.error(f"deployment profile inheritance cycle: {' -> '.join(stack + (name,))}")
        return set()
    spec = profiles.get(name)
    if not isinstance(spec, dict):
        validation.error(f"unknown or invalid deployment profile: {name}")
        return set()
    result = set(spec.get("skills", []))
    for parent in spec.get("extends", []):
        result.update(expand_profile(parent, profiles, validation, stack + (name,)))
    return result


def validate_dependency_cycles(manifest: dict, validation: Validation) -> None:
    """Reject dependency cycles so a package cannot require an unresolvable skill graph."""
    skills = manifest.get("skills", {})
    graph = {
        name: [
            dependency
            for dependency in spec.get("dependencies", [])
            if isinstance(dependency, str) and dependency in skills
        ]
        for name, spec in skills.items()
        if isinstance(spec, dict) and isinstance(spec.get("dependencies", []), list)
    }
    state: dict[str, int] = {}
    stack: list[str] = []
    reported: set[tuple[str, ...]] = set()

    def visit(name: str) -> None:
        state[name] = 1
        stack.append(name)
        for dependency in graph.get(name, []):
            if state.get(dependency, 0) == 0:
                visit(dependency)
            elif state.get(dependency) == 1:
                start = stack.index(dependency)
                cycle = tuple(stack[start:] + [dependency])
                canonical = min(cycle[i:-1] + cycle[:i] + (cycle[i],) for i in range(len(cycle) - 1))
                if canonical not in reported:
                    reported.add(canonical)
                    validation.error(f"skill dependency cycle: {' -> '.join(canonical)}")
        stack.pop()
        state[name] = 2

    for name in sorted(graph):
        if state.get(name, 0) == 0:
            visit(name)


def validate_dependencies_and_profiles(manifest: dict, validation: Validation) -> None:
    skills = manifest.get("skills", {})
    names = set(skills)
    for name, spec in sorted(skills.items()):
        if not isinstance(spec, dict):
            continue
        dependencies = spec.get("dependencies", [])
        duplicates = {item for item in dependencies if dependencies.count(item) > 1}
        if duplicates:
            validation.error(f"skills.{name}.dependencies has duplicates: {sorted(duplicates)}")
        for dependency in dependencies:
            if dependency not in names:
                validation.error(f"skills.{name} has unknown dependency: {dependency}")
            if dependency == name:
                validation.error(f"skills.{name} cannot depend on itself")
        routes_to = spec.get("routes_to", [])
        if not isinstance(routes_to, list):
            validation.error(f"skills.{name}.routes_to must be a list when present")
            continue
        for target in routes_to:
            if target not in names:
                validation.error(f"skills.{name} routes to unknown skill: {target}")
            if target == name:
                validation.error(f"skills.{name} cannot route to itself")

    validate_dependency_cycles(manifest, validation)

    profiles = manifest.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        validation.error("manifest.profiles must be a non-empty mapping")
        return
    for name in sorted(profiles):
        members = expand_profile(name, profiles, validation)
        if isinstance(profiles[name], dict) and not isinstance(profiles[name].get("specialists", False), bool):
            validation.error(f"profile {name}.specialists must be a boolean")
        for unknown in sorted(members - names):
            validation.error(f"profile {name} contains unknown skill: {unknown}")
        for member in sorted(members & names):
            if not isinstance(skills[member], dict):
                continue
            missing = set(skills[member].get("dependencies", [])) - members
            if missing:
                validation.error(
                    f"profile {name} contains {member} without dependencies {sorted(missing)}"
                )


def validate_fixtures(root: Path, manifest: dict, validation: Validation) -> None:
    names = set(manifest.get("skills", {}))
    allowed_paths = {"localized", "mechanical", "semantic", "orchestrated"}
    positive_coverage: set[str] = set()
    negative_coverage: set[str] = set()
    areas: set[str] = set()

    for kind in ("activation", "workflow", "routing"):
        path = root / "tests" / "skill-suite" / f"{kind}-cases.yaml"
        try:
            cases = load_yaml(path).get("cases")
        except ValueError as exc:
            validation.error(str(exc))
            continue
        if not isinstance(cases, list) or not cases:
            validation.error(f"{kind} fixtures require a nonempty case list")
            continue
        ids: set[str] = set()
        for case in cases:
            if not isinstance(case, dict):
                validation.error(f"{kind} case must be a mapping")
                continue
            case_id = case.get("id")
            if not isinstance(case_id, str) or not case_id.strip():
                validation.error(f"{kind} case has no id")
                continue
            if case_id in ids:
                validation.error(f"duplicate {kind} case id: {case_id}")
            ids.add(case_id)
            label = f"{kind} case {case_id}"
            if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
                validation.error(f"{label} has no prompt")

            def strings(key: str) -> set[str]:
                items = case.get(key, [])
                if not isinstance(items, list) or not all(isinstance(s, str) and s.strip() for s in items):
                    validation.error(f"{label} needs a list of nonempty strings for {key}")
                    return set()
                return set(items)

            expected = strings("expected_skills")
            forbidden = strings("forbidden_skills")
            if not expected and not forbidden:
                validation.error(f"{label} has no skill assertion")
            for skill in sorted(expected & forbidden):
                validation.error(f"{label} both requires and forbids {skill}")
            for unknown in sorted((expected | forbidden) - names):
                validation.error(f"{label} names unknown skill {unknown}")
            if kind == "activation":
                positive_coverage.update(expected)
                negative_coverage.update(forbidden)
                continue
            if not strings("required_gates"):
                validation.error(f"{label} needs required_gates")
            if kind == "workflow":
                area = case.get("area")
                if not isinstance(area, str) or not area.strip():
                    validation.error(f"{label} has no area")
                else:
                    areas.add(area)
            else:
                route = case.get("expected_path")
                if not isinstance(route, str) or route not in allowed_paths:
                    validation.error(f"{label} has invalid expected_path")
                if "forbidden_paths" in case:
                    validation.error(f"{label} must use expected_path alone, remove forbidden_paths")

    for skill in sorted(names - positive_coverage):
        validation.error(f"skill has no positive activation case: {skill}")
    for skill in sorted(names - negative_coverage):
        validation.error(f"skill has no negative activation case: {skill}")
    missing_areas = REQUIRED_WORKFLOW_AREAS - areas
    if missing_areas:
        validation.error(f"workflow fixtures omit areas: {sorted(missing_areas)}")


def tracked_file_issue(project: Path, relative: str) -> str | None:
    path = project / relative
    if not path.is_file():
        return f"missing required file {path}"
    git = shutil.which("git")
    if git is None:
        return f"cannot verify tracked file {path} without Git"
    result = subprocess.run([git, "-C", str(project), "ls-files", "--error-unmatch", "--", relative],
                            capture_output=True)
    if result.returncode:
        return f"file is not tracked in the active checkout: {path}"
    return None


def skill_files(root: Path, manifest: dict, name: str) -> set[Path]:
    directory = Path(".agents/skills") / name
    files = {directory / "SKILL.md"}
    files.update(path.relative_to(root) for path in generated_metadata_paths(root, manifest, name))
    files.update(directory / item for item in manifest["skills"][name].get("resources", []))
    return files


def check_global_orchestration(root: Path, installed: Path, validation: Validation) -> None:
    bundled = root / ".agents/skills/agent-orchestration"
    if installed.is_symlink() or installed.resolve() == bundled.resolve() or not installed.is_dir():
        validation.error(f"expected independent global skill directory: {installed}")
        return
    def inventory(folder):
        return {p.relative_to(folder) for p in folder.rglob("*") if p.is_file() or p.is_symlink()}

    for relative in sorted(inventory(bundled) | inventory(installed)):
        local, global_file = bundled / relative, installed / relative
        if (global_file.is_symlink() or not global_file.is_file() or not local.is_file()
                or global_file.read_bytes() != local.read_bytes()):
            validation.error(f"global orchestration differs from bundled copy: {relative}")


COMPONENTS = ("full", "skills", "codex", "antigravity")


def deployment_inventory(root: Path, manifest: dict, skills: set[str], components: str = "full", *, profile: str) -> set[Path]:
    resources = set(manifest["shared_resources"])
    resources.update(manifest["verification_results"][key] for key in ("schema", "adapter"))
    files = set()
    if components != "skills" and manifest["profiles"][profile].get("specialists", False):
        files.update(specialist_files(manifest, skills))
        files.update({Path("MODELS.md"), Path(".codex/config.toml")})
    for name in skills:
        files.update(skill_files(root, manifest, name))
        resources.update(manifest["skills"][name].get("deployment_files", []))
    files.update(map(Path, resources))
    if components not in COMPONENTS:
        raise ValueError(f"unknown deployment components: {components}")
    if components not in ("full", "codex"):
        files = {p for p in files if p.parts[0] != ".codex"}
    if components not in ("full", "antigravity"):
        files = {p for p in files if p.parts[:2] != (".agents", "agents")}
    if components == "skills":
        files.discard(Path("MODELS.md"))
    return files


def validate_capabilities(
    root: Path,
    project_root: Path | None,
    manifest: dict,
    validation: Validation,
    *,
    check_tools: bool,
    strict_capabilities: bool,
    selected: set[str] | None = None,
) -> None:
    skills = {name: spec for name, spec in manifest.get("skills", {}).items()
              if selected is None or name in selected}

    def capability_issue(message: str) -> None:
        (validation.error if strict_capabilities else validation.warn)(message)

    if project_root is not None:
        guidance = manifest.get("project_guidance", {})
        entrypoint = guidance.get("entrypoint") if isinstance(guidance, dict) else None
        if isinstance(entrypoint, str):
            path = project_root / entrypoint
            if not path.is_file():
                # Project guidance is a safety boundary. Missing guidance never grants permission
                # for a protected action, even when optional task capabilities are being checked.
                validation.error(f"missing project guidance entrypoint: {path}")

        for name, spec in skills.items():
            if not isinstance(spec, dict):
                continue
            requirements = spec.get("checkout_requirements", {})
            if not isinstance(requirements, dict):
                continue
            for relative in requirements.get("required", []):
                if spec.get("requires_tracked_files"):
                    issue = tracked_file_issue(project_root, relative)
                    if issue:
                        report = validation.warn if selected is None else validation.error
                        report(f"skill {name} unavailable: {issue}")
                elif not (project_root / relative).exists():
                    capability_issue(f"skill {name} unavailable; missing checkout file {project_root / relative}")
            for relative in requirements.get("optional", []):
                if not (project_root / relative).exists():
                    validation.warn(f"optional capability unavailable for skill {name}: {project_root / relative}")

    if check_tools:
        local_bins = [root / "bin"]
        if project_root is not None:
            local_bins.append(project_root / "bin")
        search_path = os.pathsep.join([os.environ.get("PATH", os.defpath), *map(str, local_bins)])
        tools = sorted(
            {
                tool
                for spec in skills.values()
                if isinstance(spec, dict)
                for tool in spec.get("required_tools", [])
            }
        )
        for tool in tools:
            if not shutil.which(tool, path=search_path):
                capability_issue(f"required tool is unavailable in PATH or checkout bin/: {tool}")
        optional_tools = sorted(
            {
                tool
                for spec in skills.values()
                if isinstance(spec, dict)
                for tool in spec.get("optional_tools", [])
            }
        )
        for tool in optional_tools:
            if not shutil.which(tool, path=search_path):
                validation.warn(f"optional tool is unavailable in PATH or checkout bin/: {tool}")


def validate_deployment_artifacts(
    path: Path | None, validation: Validation, manifest: dict | None = None, *, root: Path | None = None
) -> set[str] | None:
    if path is None:
        return None
    if not path.is_dir():
        validation.error(f"deployment root does not exist: {path}")
        return None
    declared = None
    if manifest is not None and not validation.errors:
        assert root is not None
        record_path = Path(".agents/deployment.json")
        try:
            record = json.loads((path / record_path).read_text())
            profile = record["profile"]
            declared = expand_profile(profile, manifest["profiles"], validation)
        except (OSError, KeyError, TypeError, ValueError) as error:
            validation.error(f"invalid deployment record: {error}")
            return None
        if validation.errors:
            return None
        if record.get("skills") != sorted(declared) or record.get("manifest_version") != manifest["version"]:
            validation.error(f"deployment record differs from profile {profile}")
        components = record.get("components", "full")
        if components not in COMPONENTS:
            validation.error("unknown deployment components")
            return None
        expected = deployment_inventory(root, manifest, declared, components, profile=profile)
        actual = {p.relative_to(path) for p in path.rglob("*") if p.is_file()} - {record_path}
        for relative in sorted(expected - actual):
            validation.error(f"missing deployed file: {relative}")
        for relative in sorted(actual - expected):
            validation.error(f"unexpected deployed file: {relative}")
        for relative in sorted(actual & expected):
            source, deployed = root / relative, path / relative
            if deployed.read_bytes() != source.read_bytes():
                validation.error(f"deployed content differs: {relative}")
            if (source.stat().st_mode ^ deployed.stat().st_mode) & 0o111:
                validation.error(f"deployed executable permissions differ: {relative}")
    for artifact in path.rglob("*"):
        if artifact.name == "__pycache__" or artifact.suffix == ".pyc":
            validation.error(f"forbidden generated deployment artifact: {artifact}")
    for source in path.rglob("*.md"):
        text = source.read_text(encoding="utf-8")
        for raw_target in MARKDOWN_LINK_RE.findall(text):
            target = markdown_target(source, raw_target)
            if target is not None and not target.exists():
                validation.error(
                    f"broken deployed Markdown reference: {source.relative_to(path)} -> {raw_target}"
                )
    return declared


def validate_verification_support(root: Path, manifest: dict, validation: Validation) -> None:
    support = manifest.get("verification_results")
    if not isinstance(support, dict):
        validation.error("manifest.verification_results must be a mapping")
        return
    for key in ("schema", "adapter", "fixtures"):
        value = support.get(key)
        if not isinstance(value, str) or not (root / value).exists():
            validation.error(f"verification_results.{key} does not resolve: {value!r}")
    runners = support.get("runners")
    if not isinstance(runners, list) or not runners or any(not isinstance(item, str) for item in runners):
        validation.error("verification_results.runners must be a non-empty list of strings")
    required_fixtures = support.get("required_fixtures")
    if not isinstance(required_fixtures, dict):
        validation.error("verification_results.required_fixtures must be a mapping")
    else:
        fixture_root_value = support.get("fixtures")
        fixture_root = root / fixture_root_value if isinstance(fixture_root_value, str) else None
        for runner in runners if isinstance(runners, list) else []:
            fixtures = required_fixtures.get(runner)
            if not isinstance(fixtures, list) or not fixtures:
                validation.error(f"verification_results.required_fixtures.{runner} must be a non-empty list")
                continue
            if fixture_root is None:
                continue
            for fixture in fixtures:
                if not isinstance(fixture, str) or not fixture:
                    validation.error(
                        f"verification_results.required_fixtures.{runner} has invalid fixture: {fixture!r}"
                    )
                elif not (fixture_root / fixture).is_file():
                    validation.error(
                        f"missing verification fixture for {runner}: {fixture_root / fixture}"
                    )
        undeclared = set()
        if fixture_root is not None and fixture_root.is_dir():
            undeclared = {
                path.name for path in fixture_root.iterdir() if path.is_file()
            } - {
                fixture
                for fixtures in required_fixtures.values()
                if isinstance(fixtures, list)
                for fixture in fixtures
                if isinstance(fixture, str)
            }
        for fixture in sorted(undeclared):
            validation.warn(f"verification fixture is not declared in manifest: {fixture}")
    schema_value = support.get("schema")
    if isinstance(schema_value, str) and (root / schema_value).is_file():
        try:
            schema = json.loads((root / schema_value).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            validation.error(f"invalid verification JSON schema: {exc}")
        else:
            runner_enum = schema.get("properties", {}).get("runner", {}).get("enum", [])
            if runner_enum != support.get("runners"):
                validation.error("verification runner list differs between manifest and schema")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, help="skill repository root; defaults from this script")
    parser.add_argument("--project-root", type=Path, help="active INET checkout for capability checks")
    parser.add_argument("--check-tools", action="store_true", help="check required command availability")
    parser.add_argument("--global-orchestration", type=Path, help="compare the bundled skill with an independent installation")
    parser.add_argument(
        "--strict-capabilities",
        action="store_true",
        help="make unavailable non-conditional files and tools errors instead of warnings",
    )
    parser.add_argument(
        "--deployment-root",
        type=Path,
        help="check packaged references, specialist availability and generated artifacts",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--write-metadata",
        action="store_true",
        help="regenerate skill metadata, specialist definitions and MODELS.md from the manifest",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="explicit drift-check mode (the default when --write-metadata is absent)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    root = (args.root or Path(__file__).resolve().parents[1]).resolve()
    manifest_path = root / ".agents" / "skill-suite.yaml"
    validation = Validation()
    try:
        manifest = load_yaml(manifest_path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if manifest.get("version") != 1:
        validation.error("manifest version must be 1")
    validate_project_guidance(root, manifest, validation)
    validate_specialists(root, manifest, validation, write_metadata=args.write_metadata)
    validate_frontmatter_and_metadata(
        root, manifest, validation, write_metadata=args.write_metadata
    )
    validate_references(root, manifest, validation)
    validate_dependencies_and_profiles(manifest, validation)
    validate_fixtures(root, manifest, validation)
    if args.global_orchestration:
        check_global_orchestration(root, args.global_orchestration, validation)
    deployment = args.deployment_root.resolve() if args.deployment_root else None
    selected = validate_deployment_artifacts(deployment, validation, manifest, root=root)
    validate_capabilities(
        deployment or root,
        args.project_root.resolve() if args.project_root else None,
        manifest,
        validation,
        check_tools=args.check_tools,
        strict_capabilities=args.strict_capabilities,
        selected=selected,
    )
    validate_verification_support(root, manifest, validation)

    for warning in validation.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    for error in validation.errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if validation.errors:
        print(
            f"skill-suite validation failed: {len(validation.errors)} error(s), "
            f"{len(validation.warnings)} warning(s)",
            file=sys.stderr,
        )
        return 1
    mode = "generated and validated" if args.write_metadata else "validated"
    print(
        f"skill suite {mode}: {len(manifest.get('skills', {}))} skills, "
        f"{len(validation.warnings)} warning(s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
