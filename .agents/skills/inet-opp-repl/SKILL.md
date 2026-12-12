---
name: inet-opp-repl
description: Run scoped opp_repl verification for INET workflows. Use for change-based test selection with INET's published test maps, runner discovery, and the shared verification record. Use branch cleanup or rebase skills for history changes and authorization.
---

# INET opp_repl verification

Use the checkout's gate guidance for category and scope. See [project guidance discovery](../../references/project-guidance-discovery.md). For repeated history verification, use the [incremental build recipe](../../references/incremental-builds.md).

## Capability and command discovery

Run from the INET root with `--load ./inet.opp -p inet`. If the file is absent, use `--load @opp -p inet` with `INET_ROOT` pointing at the intended checkout. [Command execution](../../references/command-execution.md)

Before map-based execution or loading an `inet.opp` with `sim_time_limits`, [check the active runner](../../references/command-execution.md#check-the-active-opp_repl-runner).

If a required check cannot run, report `NOT_RUN` with the missing capability. For the adapter, supply `--not-run-reason '<missing capability>'`.

## Select tests for a change

Use the map for the required kind to find affected cases. Use explicit selectors for focused evidence, including new cases and effective NED configurations absent from the map. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

## Match controls

Pin the source SHAs or retained result sets. Match configuration, run, seed, simulation time limit, build mode, and ingredients across controls. Reuse an identical control and record the roles it fills. Preserve control failures and investigate them independently of candidate failures.

## Result facts

Pass `--result-file "$result_json"` with a fresh path for each run. `--result-file -` can mix JSON and progress text on stdout. A setup error can exit before writing the JSON, so retain the log and exit status separately. Record the baseline and map revisions with these artifacts.

Some tests expect `FAIL` or `ERROR`. Record the observed and expected outcomes and confirm that the failure cause matches the expectation. Baseline updater statuses `KEEP`, `INSERT`, and `UPDATE` describe store operations. Follow the checkout's baseline procedure and run the scoped test after an approved update.

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `opp_repl`.

Use `inet-fingerprint-regression` for trajectory changes and the result-analysis skills for scalar and vector comparisons.
