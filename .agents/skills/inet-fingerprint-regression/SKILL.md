---
name: inet-fingerprint-regression
description: Run and diagnose INET fingerprint regression tests with opp_repl and the JSON baseline. Use for scoped execution, mismatch analysis, or approved baseline updates. Distinguish simulation differences from correctness evidence.
---

# INET fingerprint regression

Use the checkout's gate and baseline procedures. Fingerprints detect changes in selected simulation properties. Establish correctness with a direct behavior test or other independent evidence. See [project guidance discovery](../../references/project-guidance-discovery.md).

## Check the interface and baseline

[Check the runner, recipe and library](../../references/command-execution.md#check-the-active-opp_repl-runner).

The current INET baseline is `tests/fingerprint/store.json`. Each entry identifies the directory, INI file, configuration, run number, simulation time limit, ingredients, fingerprint, and expected result. The project description selects `tplx`, `~tNl`, and `~tND` by default. These select event properties, packet lengths between network nodes, and packet data between network nodes, respectively. Both packet selections also include event times and node paths.

## Select and run cases

For a diff-based run, use the fingerprint map to preview and run the affected cases. Confirm their relevance before choosing explicit filters for focused validation. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

```sh
opp_run_fingerprint_tests --load ./inet.opp -p inet -m debug \
  -f '<directly-related-regex>'
```

Use `-w` for directories, `-i` for INI files, `-c` for configurations, and `-r` for run numbers. `-f` selects cases, `-m` selects build mode, and `--ingredients` selects fingerprint ingredients. See the checkout's fingerprint migration guide for changes from `fingerprinttest`.

Use `--no-concurrent` to diagnose one simulation at a time. Put `--append-args` last because it passes subsequent arguments to `opp_run`.

The supplied INET description selects the shortest stored simulation time limit for each run and ingredient. It does not check every stored limit when multiple limits exist. Record the actual limits in the evidence.

## Diagnose results

Check executed counts and per-case observed and expected outcomes. A stored case can expect `ERROR`, so an accepted status can accompany a failed simulation. Confirm that the simulation produced the intended error and distinguish it from setup or extraction errors.

For a mismatch:

1. Record the configuration, run/seed, mode, time limit, ingredients, old/new fingerprints, and first mismatch.
2. Check changes to event order, event times, packets/tags, random streams, recorded results, or topology.
3. Use logs, event logs, captures, or results to explain the first divergence.

## Update an approved baseline

Follow the [baseline procedure](../../references/command-execution.md#compare-and-update-baselines). The updater writes directly to the JSON store and defaults to all selected stored limits, even when the tester checked only the shortest one. Before running it, compare the selected directories, INI files, configurations, runs, limits and ingredients with the approved entries. Narrow any broader selection first.

For one existing entry, set anchored directory, INI and configuration regexes and use the exact stored run, limit and ingredient. Preserve the test's ingredient restrictions. Split updates when approved entries have different limits or ingredient sets.

```sh
opp_update_fingerprint_test_results --load ./inet.opp -p inet -m debug --stored-only \
  -w "${directory_regex:?}" -i "${ini_regex:?}" -c "${config_regex:?}" -r "${run:?}" \
  --sim-time-limit "${limit:?}" --ingredients "${ingredient:?}"
git diff -- tests/fingerprint/store.json
```

Inspect the diff for unexpected values or changes to expected outcomes. Compare the rerun's actual limits with the updated entries. Use a verified API selection for additional limits, or flag those entries as unverified.

For an approved new configuration, replace `--stored-only` with `--no-stored-only` and select the approved run and ingredients. To use the INI simulation time limit, confirm it exists and omit `--sim-time-limit`. Omit `--no-stored-only` from the subsequent test command to check the stored expectations.

## Record evidence

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `fingerprint`. Pass `--artifact "$case_inventory"` pointing to a retained file listing the actual simulation time limit and ingredients for each configuration and run. The v1 envelope links that file. Successful `UPDATE` and `INSERT` operations are `INCONCLUSIVE` for correctness. An execution error takes precedence.
