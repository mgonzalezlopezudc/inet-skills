#!/usr/bin/env python3
"""Assemble one declared skill-suite deployment profile without cache artifacts."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

SCRIPT_DIRECTORY = Path(__file__).resolve().parent
if str(SCRIPT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIRECTORY))

from validate_skill_suite import (
    Validation,
    expand_profile,
    load_yaml,
    COMPONENTS,
    deployment_inventory,
    tracked_file_issue,
    validate_dependencies_and_profiles,
    validate_deployment_artifacts,
    validate_frontmatter_and_metadata,
    validate_project_guidance,
    validate_references,
    validate_specialists,
    validate_verification_support,
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--components", choices=COMPONENTS, default="full")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--root", type=Path, help="skill repository root")
    parser.add_argument("--project-root", type=Path, help="active INET checkout for profile gates")
    return parser.parse_args(argv)


def package_profile(
    *, root: Path, profile_name: str, output: Path, project_root: Path | None, components: str = 'full'
) -> tuple[list[str], list[str]]:
    manifest = load_yaml(root / ".agents" / "skill-suite.yaml")
    validation = Validation()
    validate_project_guidance(root, manifest, validation)
    validate_specialists(root, manifest, validation)
    validate_frontmatter_and_metadata(root, manifest, validation, write_metadata=False)
    validate_references(root, manifest, validation)
    validate_dependencies_and_profiles(manifest, validation)
    validate_verification_support(root, manifest, validation)
    profiles = manifest.get("profiles", {})
    skills = sorted(expand_profile(profile_name, profiles, validation))
    if validation.errors:
        return [], validation.errors
    for name in skills:
        spec = manifest["skills"][name]
        if spec.get("requires_tracked_files"):
            if project_root is None:
                validation.error(f"profile {profile_name} has checkout capability gates; --project-root is required")
                break
            for relative in spec["checkout_requirements"]["required"]:
                issue = tracked_file_issue(project_root, relative)
                if issue:
                    validation.error(f"profile {profile_name} unavailable: {issue}")
    if output.exists():
        validation.error(f"output already exists; choose a new directory: {output}")
    if validation.errors:
        return [], validation.errors

    for relative in sorted(deployment_inventory(root, manifest, set(skills), components, profile=profile_name)):
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / relative, destination)

    (output / ".agents" / "deployment.json").write_text(
        json.dumps(
            {"manifest_version": manifest["version"], "profile": profile_name, "skills": skills, "components": components},
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    validate_deployment_artifacts(output, validation, manifest, root=root)
    return skills, validation.errors


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    root = (args.root or Path(__file__).resolve().parents[1]).resolve()
    output = args.output.resolve()
    project_root = args.project_root.resolve() if args.project_root else None
    skills, errors = package_profile(
        root=root,
        profile_name=args.profile,
        components=args.components,
        output=output,
        project_root=project_root,
    )
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    print(f"packaged profile {args.profile}: {len(skills)} skills -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
