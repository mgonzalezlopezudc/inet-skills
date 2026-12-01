---
name: inet-opp-repl
description: Run scoped opp_repl verification for INET workflows. Use for interface discovery, dependency-based configuration selection, and the shared verification record. Distinguish test results from baseline-update results. Use branch cleanup or rebase skills for history changes and authorization.
---

# INET opp_repl verification

Use the checkout's gate guidance for category and scope. For coverage-map selection and matched controls, use the [workflow contract](references/workflow-contract.md). For repeated history verification, use the [incremental build recipe](../../references/incremental-builds.md). See [project guidance discovery](../../references/project-guidance-discovery.md).

## Capability and command discovery

Run the selected command from the INET root with `--load . -p inet` to use its `inet.opp`. If that file is absent, use `--load @opp -p inet` with `INET_ROOT` pointing at the intended checkout. See [command execution](../../references/command-execution.md) for loading the environment.

If the checkout uses a newer aspect such as `sim_time_limits` or a CI selector missing locally, use the `opp_repl` revision selected by the checkout's workflow. Source OMNeT++ and INET first, then activate the compatible runner environment. If running from a Python source checkout, select its entry point on `PATH` and put its module directory first on `PYTHONPATH`. Verify the specific command with `command -v` and the module with `python3 -c 'import opp_repl; print(opp_repl.__file__)'`. An `unknown aspect(s) ['sim_time_limits']` error identifies the incompatible runner before tests execute. Keep the project recipe intact.

If the required runner, selection data, or options remain unavailable, report `NOT_RUN` with the missing capability. For the adapter, supply `--not-run-reason '<missing capability>'`.

## Dependency mapping and scope

For selection from changed paths, use the active `dependency.json` and the checked-out NED/package/feature graph to map:

```text
changed paths or commits -> NED packages -> features -> simulation configurations
```

Record the mapping that justified the selection. When the request names configurations, use that direct selector. Report missing mappings as coverage gaps.

## Result facts

Some tests expect `FAIL` or `ERROR`. Record the observed and expected outcomes and confirm that the failure cause matches the expectation. Baseline updater statuses `KEEP`, `INSERT`, and `UPDATE` describe store operations. Follow the checkout's baseline procedure and run the scoped test after an approved update.

For a machine-readable handoff, use the skill-suite `.agents/scripts/normalize_verification.py --runner opp_repl` adapter with the scoped invocation, exit code, raw output, and recorded changed-result expectation and approval.

Use `inet-fingerprint-regression` for fingerprint-specific first-divergence and baseline reasoning, and the result skills for quantitative scalar/vector interpretation. Use `inet-branch-cleanup` or `inet-branch-rebase` for branch construction, immutable refs, recovery, and human approval gates.
