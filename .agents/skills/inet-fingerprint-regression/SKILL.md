---
name: inet-fingerprint-regression
description: Run and diagnose INET fingerprint regression tests with opp_repl and the JSON baseline. Use for scoped execution, mismatch analysis, or approved baseline updates. Distinguish simulation differences from correctness evidence.
---

# INET fingerprint regression

Use the checkout's gate and baseline procedures. Fingerprints detect changes in selected simulation properties. Establish correctness with a direct behavior test or other independent evidence. See [project guidance discovery](../../references/project-guidance-discovery.md).

## Check the interface and baseline

Run from the INET root with `--load . -p inet`. If the checkout has no `inet.opp`, use `--load @opp -p inet` with `INET_ROOT` pointing at it. When the recipe declares `sim_time_limits`, select the runner revision from the checkout's fingerprint workflow before the first run. Source OMNeT++ and INET before activating the runner environment, then check its executable and Python import path. See [command execution](../../references/command-execution.md).

The current INET baseline is `tests/fingerprint/store.json`. Each entry identifies the directory, INI file, configuration, run number, simulation time limit, ingredients, fingerprint, and expected result. The project description selects `tplx`, `~tNl`, and `~tND` by default. These select event properties, packet lengths between network nodes, and packet data between network nodes, respectively. Both packet selections also include event times and node paths.

## Select and run cases

When starting from a changed path or diff, use the [published test map](../../references/coverage-repository.md#select-tests-for-a-change) to find candidate fingerprint configurations. Confirm their relevance to the change before choosing explicit filters for focused validation.

Use the mode required by the checkout. The runner builds by default. `--no-build` requires matching current binaries, including for configuration discovery in some dry runs.

```sh
opp_run_fingerprint_tests --load . -p inet -m debug \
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

Follow the checkout's baseline procedure and obtain approval for the exact change. Pass the approved filters, mode, simulation arguments, and ingredients to the updater. Keep an explicit `--ingredients` restriction from the test invocation.

```sh
opp_update_fingerprint_test_results --load . -p inet -m debug \
  -f '<directly-related-regex>'
git diff -- tests/fingerprint/store.json
```

The command writes directly to the JSON store. `KEEP`, `UPDATE`, and `INSERT` describe store operations.

The updater processes all selected stored limits by default while the tester can select only the shortest stored limit. Compare the rerun's actual limits with the updated entries. Use a verified API selection for additional limits, or flag those entries as unverified.

For an approved new configuration, use `--no-stored-only` with exact directory, INI, and configuration filters plus `-r 0`. New entries use the INI simulation time limit. Confirm that this limit exists. Omit `--no-stored-only` from the subsequent test command to check the stored expectations.

## Record evidence

For a machine-readable handoff, use the skill-suite adapter `.agents/scripts/normalize_verification.py --runner fingerprint` with the invocation, raw output, exit code, actual time limits, ingredients, and recorded expected changes and approval. The adapter reports `UPDATE` and `INSERT` as `INCONCLUSIVE`.
