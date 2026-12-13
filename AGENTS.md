# Working in the INET skill source repository

The skill source is maintained separately from an INET checkout and must remain usable without a local deployment of its skills.

Handle bounded tasks directly. For delegation or independent specialist review, follow [INET agent orchestration](.agents/skills/inet-agent-orchestration/SKILL.md) for role selection, reasoning effort, context and cost controls.

For work that depends on INET project requirements, follow [project guidance discovery](.agents/references/project-guidance-discovery.md) in the active INET checkout.

For commit messages and pull request descriptions in this repository, follow the [writing guidance for human reviewers](.agents/skills/inet-pull-request-authoring/SKILL.md#write-descriptions-for-human-review).

Use Python 3.11 or newer with `yaml` and `jsonschema`. Run the following checks after changes. They verify package structure and executable helpers. Use the [decision evaluations](tests/skill-suite/evaluations/README.md) to assess agent behavior separately.

```sh
python3 scripts/validate_skill_suite.py --root . --check
python3 -m unittest discover -s tests/skill-suite -p 'test_*.py' -v
```

The suite includes walkthrough validation. For standards processor changes, also run its tests.

```sh
PYTHONPATH=python python3 -m unittest discover -s python/inet/standards -t python
```

For the optional IEEE checks, set `INET_STANDARDS_CORPUS` to the shared IEEE index and `INET_STANDARDS_PAGES` to its `documents/ieee80211-2024/pages` directory.

Declare each skill's additional files under its `resources` in `.agents/skill-suite.yaml`, relative to the skill directory. The packager includes `SKILL.md` and generated metadata automatically.

Validate an isolated profile outside the repository. Use a fresh output directory for each profile. The default profile exercises both platforms' specialist bindings.

```sh
package_parent="$(mktemp -d)"
python3 scripts/package_skill_suite.py --root . --profile default \
  --output "$package_parent/deployment"
python3 scripts/validate_skill_suite.py --root . --check \
  --deployment-root "$package_parent/deployment"
```

Use `apply_patch` for hand-authored changes. Edit shared specialist definitions and skill metadata in `.agents/skill-suite.yaml`. Run `python3 scripts/validate_skill_suite.py --root . --write-metadata` to regenerate the platform files and [model catalog](MODELS.md). Keep package output outside active INET checkouts and skill copies.
