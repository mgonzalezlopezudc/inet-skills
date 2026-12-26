# INET command execution

## Load the environment in the command that uses it

On this host, use `$HOME/omnetpp` for builds, simulations (including Qtenv), standalone LLDB, tests, chart exports and all other commands that run without the IDE. [Run IDE-dependent commands](#run-ide-dependent-commands) separately. On other hosts, use the checkout's configured installation.

If the INET checkout has a trusted `.envrc` for the selected installation, source it from the checkout root in the same shell as the tool command.

```bash
source ./.envrc && command -v opp_run opp_run_dbg inet
```

If `.envrc` is missing or selects a different installation, run from the target INET root. Adjust the path on other hosts.

```bash
export OMNETPP_ROOT="$HOME/omnetpp"
source "$OMNETPP_ROOT/setenv" -q && source ./setenv -q
```

Source the setup before enabling `set -u`. Current setup scripts read optional variables that can be unset. Verify `INET_ROOT` and the executable paths after switching worktrees or installations.


# Independent reviews and usage

Follow the [orchestration cost controls](../../inet-agent-orchestration/SKILL.md#control-cost) for batch sizing, usage limits and retries. Pin user-required [reviewer settings](reporting.md#files-for-the-renderer) before dispatch. On resume, check existing records against the revision and current requirements. Reuse matching reviews and reassign only missing or incompatible ones. For one fresh context per test, give each reviewer the pinned revision, exact test path, source edition or locator, and record contract. Share clause indexes and harness entry points. Withhold earlier verdicts. Record any unmet model, effort, or context requirement.

Preserve each explicit model, effort, speed, context and budget constraint throughout the pilot, escalation and retries. Fill only unspecified settings. Before dispatch, verify the chosen model and effort together against the active runner, including fixed roles. If a required setting cannot be verified or satisfied, report it and leave the affected work pending unless a substitute is authorized.

For cost-sensitive pilots, prefer **GPT-6.1 Terra, medium effort** on Codex or **Gemini 4 Hydrogen, medium effort** (`flash` subagent tier) on Antigravity when compatible. For example, an effort-only requirement of High permits Terra High. Prefer Standard speed on Codex when selectable. Verify speed separately through runner controls or telemetry. Report it as unverified when unavailable.

Cover a simple field check, an exchange, and a fixture or edition ambiguity. Verify the clauses, fixture deductions, and verdicts before scaling. For multistep timing or role rules and consequential disagreements, consider the default `inet-reviewer` configuration in `MODELS.md` when installed or **GPT-6.2 Sol, medium** on Codex when constrained. Apply the same compatibility checks before switching.



[Locate the standards processor](../../references/command-execution.md#run-the-standards-processor) before running the examples.

For INET standards evidence, follow the active checkout's route for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)

Set `standards_root` to the absolute path of the shared PDF directory, commonly the workspace sibling `inet-standards`, and `pdf` to the selected [edition's filename](references/documents.md). Reuse the shared IEEE index across audits. If only checkout-local standards are available, use their existing index or build in scratch space.

```sh
./bin/process-standards status \
  --standards-dir "$standards_root" --output "$standards_root/processed/ieee" \
  --pdf "$standards_root/$pdf"
```

`status` can exit successfully with a missing index. Check for `corpus=ready`, `extractor=fresh` and a `fresh` entry for the requested edition. Use `--pdf` to exclude unrelated PDFs. A build replaces its output corpus, so include all reviewed IEEE sources available in the shared directory when rebuilding. Use a separate output for partial builds or extractor comparisons.

---
name: inet-statistical-tests
description: Run INET statistical regression tests with opp_run_statistical_tests and the separate statistics baseline repository. Use for test scope, scalar baseline comparisons, missing baselines, statistical CI failures, or worktree verification. Do not use for the legacy R-based tests/statistical/*.test harness or hypothesis-test design.
---

# INET statistical result regression tests

The runner compares scalar rows against stored `.sca` files. Follow the checkout's gate and baseline procedures. [Project guidance discovery](../../references/project-guidance-discovery.md)

Legacy `tests/statistical/*.test` files with `%postrun-command: Rscript check.r` belong to the OMNeT++ test harness. The `opp_repl` statistical runner selects INI configurations.
---
name: inet-chart-tests
description: Run INET chart regression tests with opp_run_chart_tests and the media baseline repository. Use for chart selection, image differences, missing reference images, or chart CI failures. Do not use for new plots or scalar regression tests.
---

# INET chart tests

Use the checkout's gate and baseline procedures for mode, build freshness, and baseline selection. [Project guidance discovery](../../references/project-guidance-discovery.md)

## Check the runner and environment
