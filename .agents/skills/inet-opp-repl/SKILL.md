---
name: inet-opp-repl
description: Run scoped opp_repl verification for INET workflows. Use for change-based test selection with INET's published test maps, runner discovery, and the shared verification record. Use branch cleanup or rebase skills for history changes and authorization.
---

# INET opp_repl verification

Use the checkout's gate guidance for category and scope. See [project guidance discovery](../../references/project-guidance-discovery.md). For repeated history verification, use the [incremental build recipe](../../references/incremental-builds.md).

## Capability and command discovery

[Check the runner, recipe and library](../../references/command-execution.md#check-the-active-opp_repl-runner) before selecting cases.

If a required check cannot run, report `NOT_RUN` with the missing capability. For the adapter, supply `--not-run-reason '<missing capability>'`.

## Select tests for a change

Use the map for the required kind to find affected cases. Use explicit selectors for focused evidence, including new cases and effective NED configurations absent from the map. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

## Match controls

Pin the source SHAs or retained result sets. Match configuration, run, seed, simulation time limit, build mode, and ingredients across controls. Reuse an identical control and record the roles it fills. Preserve control failures and investigate them independently of candidate failures.

## Result facts

For suite runners that support it, pass `--result-file "$result_json"` with a fresh path for each run. `--result-file -` can mix JSON and progress text on stdout. A setup error can exit before writing the JSON, so retain the log and exit status separately. Record the baseline and map revisions with these artifacts.

Some tests expect `FAIL` or `ERROR`. Record observed and expected outcomes and confirm the failure cause. `KEEP`, `INSERT` and `UPDATE` describe store operations. Follow the [baseline procedure](../../references/command-execution.md#compare-and-update-baselines) for replacements.

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `opp_repl`. For grouped runs, `cases_executed` counts outer tasks excluding skips and cancellations. Report individual ingredient checks separately when needed.

Use `inet-fingerprint-regression` for trajectory changes. The `results` profile provides `omnetpp-result-analysis` and `omnetpp-result-plotting` for scalar and vector comparisons.
