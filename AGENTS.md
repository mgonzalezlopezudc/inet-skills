# Working in the INET skill source repository

The skill source is maintained separately from an INET checkout and must remain usable without a local deployment of its skills.

Handle bounded tasks directly. For delegation or independent specialist review, follow [INET agent orchestration](.agents/skills/inet-agent-orchestration/SKILL.md) for role selection, reasoning effort, context and cost controls.

For work that depends on INET project requirements, follow [project guidance discovery](.agents/references/project-guidance-discovery.md) in the active INET checkout.

On this host, use `~/omnetpp` for all OMNeT++ work except commands that require the IDE. Run those commands, including headless `opp_neddoc`, in the [isolated OMNeT++ 6.5 environment](.agents/references/command-execution.md#run-ide-dependent-commands) under `~/omnetpp-6.5` (installed here as `~/omnetpp-6.5.0`).

For commit messages and pull request descriptions in this repository, follow the [writing guidance for human reviewers](.agents/skills/inet-pull-request-authoring/SKILL.md#write-descriptions-for-human-review).

Before changing a Codex specialist binding, verify the model and effort against the active runner. Update `CODEX_MODEL_EFFORTS` in `scripts/validate_skill_suite.py` when the supported choices change. Keep role assignments in the manifest.

Run the following checks after changes on a POSIX host with Python 3.11 or newer, `yaml` and `jsonschema`. The fingerprint tests use `fcntl.flock`. These checks verify package structure and executable helpers, including walkthrough validation. Use the [decision evaluations](tests/skill-suite/evaluations/README.md) to assess agent behavior separately.

```sh
python3 scripts/validate_skill_suite.py --root . --check
python3 -m unittest discover -s tests/skill-suite -p 'test_*.py' -v
python3 -m unittest discover -s tests/skill-suite/evaluations/fleet -v
```

For changes to agent behavior, use the [fleet evaluation guide](tests/skill-suite/evaluations/fleet/README.md) to compare the affected workflows and their controls before publishing. Report which results came from saved actions and which came from fresh model runs. Keep paid trials and private transcript scans separate from CI.

The vector plot integration test needs the OMNeT++ Python environment with Matplotlib. If the suite skips it, run `python3 -m unittest discover -s tests/skill-suite -p 'test_plot_vector.py' -v` in that environment when changing the plotter.

For standards processor changes, also run its tests.

```sh
PYTHONPATH=python python3 -m unittest discover -s python/inet/standards -t python
```

For the optional IEEE checks, set `INET_STANDARDS_CORPUS` to the shared IEEE index and `INET_STANDARDS_PAGES` to its `documents/ieee80211-2024/pages` directory.

In `.agents/skill-suite.yaml`, declare skill-local files under `resources` relative to the skill directory. Use `deployment_files` for files elsewhere in the repository, with paths relative to its root. The packager includes `SKILL.md` and generated metadata automatically.

List skills required in the same profile under `dependencies`. Use `routes_to` for optional handoffs named in backticks. A Markdown link to another skill requires a dependency.

Validate an isolated profile outside the repository. Use a fresh output directory for each profile. The default profile exercises both platforms' specialist bindings.

```sh
package_parent="$(mktemp -d)"
python3 scripts/package_skill_suite.py --root . --profile default \
  --output "$package_parent/deployment"
python3 scripts/validate_skill_suite.py --root . --check \
  --deployment-root "$package_parent/deployment"
```

Use the runner's structured file-edit tool (such as `apply_patch` in Codex or `edit_file`/`write_file` in Antigravity) for hand-authored changes. Edit shared specialist definitions and skill metadata in `.agents/skill-suite.yaml`. Run `python3 scripts/validate_skill_suite.py --root . --write-metadata` to regenerate Codex skill metadata (`agents/openai.yaml`), specialist definitions (`.codex/agents/*.toml` and `.agents/agents/*.md`), and the [model catalog](MODELS.md). The validator checks the hand-authored limits in `.codex/config.toml`. Keep package output outside active INET checkouts and skill copies.
