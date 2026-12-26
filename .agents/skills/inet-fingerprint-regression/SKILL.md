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

Use `-w` for directories, `-i` for INI files, `-c` for configurations, and `-r` for run numbers. `-f` selects cases and `-m` selects build mode. See the checkout's fingerprint migration guide for changes from `fingerprinttest`.

For both tests and updates, pass one `--ingredients VALUE` pair per requested ingredient. Use `--ingredients '~tNl'` for packet lengths alone. To include packet data too, use `--ingredients '~tNl' --ingredients '~tND'`. A comma-separated value is one key and can select zero stored tasks. Check the selected run and ingredients before treating a successful exit as evidence.

Use `--no-concurrent` to diagnose one simulation at a time. Put `--append-args` last because it passes subsequent arguments to `opp_run`.

The supplied INET description selects the shortest stored simulation time limit for each run and ingredient. It does not check every stored limit when multiple limits exist. Record the actual limits in the evidence.

## Diagnose results

Check executed counts and per-case observed and expected outcomes. A stored case can expect `ERROR`, so an accepted status can accompany a failed simulation. Confirm that the simulation produced the intended error and distinguish it from setup or extraction errors.

For a mismatch:

1. Record the configuration, run/seed, mode, time limit, ingredients, old/new fingerprints, and first mismatch.
2. Check changes to event order, event times, packets/tags, random streams, recorded results, or topology.
3. Use logs, event logs, captures, or results to explain the first divergence.

## Update an approved baseline

Follow the [baseline procedure](../../references/command-execution.md#compare-and-update-baselines). The updater writes directly to the JSON store and defaults to all selected stored limits, even when the tester checked only the shortest one. With `--stored-only`, the runner can append stored iteration-variable filters after applying `-r` to numeric runs. Even `-r 0` can select many entries.

The [selection helper](scripts/select_update.py) uses a POSIX advisory lock on the whole store from validation through writing. Keep other writers, including native updaters and editors, idle until it exits. Even updates to different keys rewrite the same file.

Run the helper from the INET root with the checkout's `inet.opp` and a Python environment that imports the matching `opp_repl`. The helper disables builds, so use a current build for `mode`. Set `skill_dir` to this skill's directory and prepare a separate JSON file named by `entry` for one approved key.

- Set `operation=update` and copy the complete stored object, preserving the integer or filter string in `run_number`. Both invocations check the original fingerprint and expected outcome.
- Set `operation=insert` for a new key. Supply `working_directory`, `ini_file`, `config`, integer `run_number`, explicit `sim_time_limit` and `ingredients` for one ingredient. Both invocations require the key to be absent.

```sh
python3 "$skill_dir/scripts/select_update.py" --operation "${operation:?}" --mode "${mode:?}" "${entry:?}"
```

Match the preview's `Selected` line to the approval. For default ingredients, check the additional simulation arguments from the same run and limit, such as computed checksums from `~tND`. Set `preview_sha` to the reviewed `Preview SHA-256` value. Reuse the same operation and entry file. The helper rechecks the digest under the store lock before writing the selected ingredient. If it differs, review a fresh preview.

Success requires exactly one `KEEP` or `UPDATE` for an existing key, or one `INSERT` for a new key. Preserve the status when inspecting the diff.

```sh
(
  status=0
  python3 "$skill_dir/scripts/select_update.py" --operation "${operation:?}" --mode "${mode:?}" "${entry:?}" --apply "${preview_sha:?}" || status=$?
  diff_status=0
  git diff -- tests/fingerprint/store.json || diff_status=$?
  if [ "$status" -eq 0 ]; then status=$diff_status; fi
  exit "$status"
)
```

Inspect the diff for unexpected values or changes to expected outcomes. Compare the rerun's actual limits with the updated entries. Use a verified API selection for additional limits, or flag those entries as unverified.

## Record evidence

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `fingerprint`. Pass `--artifact "$case_inventory"` pointing to a retained file listing the actual simulation time limit and ingredients for each configuration and run. The v1 envelope links that file. Successful `UPDATE` and `INSERT` operations are `INCONCLUSIVE` for correctness. An execution error takes precedence.
