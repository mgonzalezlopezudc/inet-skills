---
name: inet-statistical-tests
description: Run INET statistical regression tests with opp_run_statistical_tests and the separate statistics baseline repository. Use for test scope, scalar baseline comparisons, missing baselines, statistical CI failures, or worktree verification. Do not use for the legacy R-based tests/statistical/*.test harness or hypothesis-test design.
---

# INET statistical result regression tests

The runner compares scalar rows against stored `.sca` files. Follow the checkout's gate and baseline procedures. [Project guidance discovery](../../references/project-guidance-discovery.md)

Legacy `tests/statistical/*.test` files with `%postrun-command: Rscript check.r` belong to the OMNeT++ test harness. The `opp_repl` statistical runner selects INI configurations.

## Prepare the worktree

Use the workflow's `opp_repl` revision and Python requirements for CI reproduction. [Resolve the statistical baseline](../../references/command-execution.md#resolve-the-pinned-baseline)

Record the `statistics` revision and any local changes. Use the same baseline revision for both sides of a source comparison.

## Preview and run the selected cases

For a diff-based run, use the statistical map with the baseline resolved for the checkout and check the selection before execution. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

From the INET root, set `mode` and the working-directory, INI, and configuration regexes for the intended cases. Keep these arguments for the run and its diagnostic reruns.

```bash
scope=(--load ./inet.opp -p inet -m "$mode" -w "$directory_regex" -i "$ini_regex" -c "$config_regex")
opp_run_statistical_tests "${scope[@]}" --dry-run --no-build
```

A dry run can load the INET library for configuration discovery. Use `--no-build` only with a current library for the selected mode. The current `inet.opp` pins statistical tests to run 0. In runners that pass the fixed run directly, it takes precedence over `-r`. Check the actual run numbers before making claims about other runs.

## Diagnose failures

Rerun the failed selection serially and retain the log:

```bash
opp_run_statistical_tests "${scope[@]}" \
    --no-concurrent -l INFO -L INFO --log-file statistical.log
```

Expected scalars live at `statistics/<simulation-directory>/<ini-file>-<config>-#<run>.sca`. Missing references report `ERROR`. A sparse baseline checkout can omit a file present in its pinned commit. [Check and restore the reference](../../references/command-execution.md#check-for-a-sparse-baseline-file)

Look for a fresh `.diff` beside the reference and a `.csv` when common rows changed. A prior CSV can outlive a comparison that creates no new CSV.

In `opp_repl.test.statistical`, comparison normally checks exact scalar values after applying result filters. Check any configured threshold separately from the CSV's diagnostic relative-error column. The runner's stored/current comparison uses `only_stored` and `only_current` for rows unique to either side. The Python comparator's `only_1` and `only_2` aliases refer to the first and second inputs. `different` contains changed values for keys found on both sides.

The runner converts results through `opp_scavetool` and can remove the current `.vec`, `.vci`, and `.sca`. Use a separate scoped simulation to retain raw results.

Record actual runs, task reasons, and log or diff paths. Use the checkout's baseline procedure and `opp_update_statistical_test_results` for approved replacements. Keep the approved selectors and simulation arguments and rerun the same selection.
