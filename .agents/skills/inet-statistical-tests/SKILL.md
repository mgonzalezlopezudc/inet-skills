---
name: inet-statistical-tests
description: Run INET statistical regression tests with opp_run_statistical_tests and the separate statistics baseline repository. Use for test scope, scalar baseline comparisons, missing baselines, statistical CI failures, or worktree verification. Do not use for the legacy R-based tests/statistical/*.test harness or hypothesis-test design.
---

# INET statistical result regression tests

Use the checkout's gate and baseline procedures for mode, freshness, selection, and baseline changes. The runner compares scalar rows from simulation output against stored `.sca` files. Use the project's result-analysis procedure for distributional claims. See [project guidance discovery](../../references/project-guidance-discovery.md).

Legacy `tests/statistical/*.test` files with `%postrun-command: Rscript check.r` belong to the OMNeT++ test harness. The `opp_repl` statistical runner selects INI configurations.

## Prepare the worktree

Use the `opp_repl` revision and Python requirements selected by `.github/workflows/statistical-tests.yml` for CI reproduction. To resolve the source commit's baseline in an isolated worktree, use the baseline command from the active workflow. The current workflow checks out the baseline under `statistics/`. See [command execution](../../references/command-execution.md) for environment loading.

```bash
opp_checkout_test_baselines --load . -p inet statistical
```

Record the `statistics` revision and any local changes. Keep the baseline and environment fixed for base-versus-feature comparisons. A newer baseline can produce differences unrelated to the feature.

## Preview and run the selected cases

For a diff-based run, use the statistical map with the baseline resolved for the checkout and check the selection before execution. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

For a focused check, run from the INET root with filters that identify the cases. `-w`, `-i`, and `-c` filter the working directory, INI filename, and configuration. Use the workflow's scope and mode for CI reproduction.

```bash
opp_run_statistical_tests --load . -p inet -m debug \
    -w '^examples/wireless(/|$)' -i '^omnetpp\.ini$' -c '^MyConfig$' --dry-run
```

A dry run can load the INET library for configuration discovery. Use `--no-build` only with a current library for the selected mode. Remove `--dry-run` to execute. The current `inet.opp` pins statistical tests to run 0. In runners that pass the fixed run directly, it takes precedence over `-r`. Check the actual run numbers before making claims about other runs.

## Diagnose failures

Rerun the failed selection serially and retain the log:

```bash
opp_run_statistical_tests --load . -p inet -m debug -w '^examples/wireless(/|$)' \
    --no-concurrent -l INFO -L INFO --log-file statistical-wireless.log
```

Expected scalars live at `statistics/<simulation-directory>/<ini-file>-<config>-#<run>.sca`. Missing references report `ERROR`. Look for a fresh `.diff` beside the reference and a `.csv` when common rows changed. A prior CSV can outlive a comparison that creates no new CSV.

In `opp_repl.test.statistical`, comparison normally checks exact scalar values after applying result filters. Check any configured threshold separately from the CSV's diagnostic relative-error column. The runner's stored/current comparison uses `only_stored` and `only_current` for rows unique to either side. The Python comparator's `only_1` and `only_2` aliases refer to the first and second inputs. `different` contains changed values for keys found on both sides.

The runner converts results through `opp_scavetool` and can remove the current `.vec`, `.vci`, and `.sca`. Use a separate scoped simulation to retain raw results.

Record actual runs, task reasons, and log or diff paths. Use the checkout's baseline procedure and `opp_update_statistical_test_results` for approved replacements. Keep the approved selectors and simulation arguments and rerun the same selection.
