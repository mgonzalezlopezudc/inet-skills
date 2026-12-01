# Shared opp_repl workflow contract

## Select tests with a coverage map

Follow the checkout's gate guide for obtaining the map, then check the selector and runner help separately. In versions with the following options, `opp_select_tests` takes `--map` while `opp_run_fingerprint_tests` takes `--test-map`. Run the selector from the INET root.

```sh
opp_select_tests --load . -p inet --changes "$base...worktree" \
  --map "$map_dir" --kind fingerprint --explain --ignore-environment
```

Use `"$base...$head"` for committed changes. Record the map revision, any environment differences, and the reported selection. `--ignore-environment` is for local selection when the project guide calls for it. Use the workflow's actual environment and flags when reproducing CI.

If the compatible source checkout is on `PYTHONPATH` and lacks an installed `opp_select_tests` entry point, invoke the same parser with the same arguments:

```sh
python3 -c 'from opp_repl.main import select_tests_main; select_tests_main()' \
  --load . -p inet --changes "$base...worktree" --map "$map_dir" \
  --kind fingerprint --explain --ignore-environment
```

## Comparison discipline

Pin the source SHAs or retained result sets. Match configuration, run, seed, simulation time limit, build mode, and ingredients across controls. Reuse an identical control and record the roles it fills. Preserve control failures and investigate them independently of candidate failures.

Keep the baseline identity and coverage map revision alongside the log, exit status, and report supplied through `--result-file`. The coverage map affects selection. Copy needed diagnostics out of temporary result directories before cleanup.
