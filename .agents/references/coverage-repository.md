# INET coverage repository

[inet-framework/coverage](https://github.com/inet-framework/coverage) publishes execution data from instrumented runs of INET `master`. Use `map/` to find candidate tests and the coverage reports to find source paths and branches worth exercising. Record the INET commit of each artifact used. `map/header.json` and `latest.json` can describe different commits when a report is published without a new map.

## Select tests for a change

Follow the checkout's gate guide for test category, scope, and map acquisition. Start with the selector's default discovery from the INET root. `opp_repl` checks the local map and the coverage checkout configured by `test_map_repository` in `inet.opp`. When an ancestor map is available, it chooses the one closest to the comparison base. Set `base` to that comparison base and use `"$base...$head"` for committed changes. Use `--ignore-environment` for local selection when the checkout's guide calls for it.

```sh
opp_select_tests --load . -p inet --changes "$base...worktree" \
  --kind fingerprint --explain --ignore-environment
```

Use the required `--kind` or repeat it for multiple kinds. To select with a specific CI artifact, add `--map` pointing to the directory containing `header.json`. The selector can continue after an ancestry warning for an extracted map. Before using it for a gate, verify ancestry with `git merge-base --is-ancestor "$map_commit" "$base"`. Use the `.commit` field of `header.json` and the resolved comparison base (`B` in the selector's `Changes` line).

If local and CI maps are unavailable, reuse a public coverage checkout or clone it to a fresh `coverage_repo` path. Repeat selection with `--map "$coverage_repo"` to search that repository's history for the newest map whose INET commit is an ancestor of the base.

```sh
git clone --branch master --single-branch --filter=blob:none --no-checkout \
  https://github.com/inet-framework/coverage.git "$coverage_repo"
```

To run the map-selected cases, pass the same `--changes` to the suite runner and use `--test-map` with the chosen map directory. With `--test-map` alone, `opp_run_fingerprint_tests` uses the map to weight splits. Follow the checkout's workflow when reproducing CI, including its environment and flags. See the [opp_repl test map guide](https://github.com/omnetpp/opp_repl/blob/main/doc/test_map.md).

If the map commands are missing, load the INET environment and select the `opp_repl` revision used by the checkout's relevant workflow. See [command execution](command-execution.md). If running that source checkout on `PYTHONPATH` without installed console scripts, use `python3 -c 'from opp_repl.main import select_tests_main; select_tests_main()'` with the same arguments. Use `show_test_map_main` for `opp_show_test_map`.

Record the map source and INET commit, comparison range, and environment differences. For each kind, keep the reported `selected N of M` count or the `all tests are selected` reason. A selection previews which tests to run. Report a zero-case selection as `NOT_RUN` for test execution.

Check the selection against the active tests and the changed behavior. Include relevant direct cases absent from the map, including new tests. If the selector finds no ancestor map, check for shallow history and try a compatible CI artifact or older map. If selection is still unavailable, run the directly related cases and report any required map-based check as unrun.

## Find tests that used a path or function

Use the map directory printed by the selector or an already extracted map with `header.json` as `map_dir`. For a standalone lookup from a coverage checkout, extract its `map/` tree. Use a coverage repository revision in place of `HEAD` to query an older snapshot.

```sh
map_parent=$(mktemp -d)
git -C "$coverage_repo" archive HEAD map | tar -xf - -C "$map_parent"
map_dir="$map_parent/map"
```

Use `path` relative to the INET root and take `line` from that file at the INET commit in `header.json`.

```sh
opp_show_test_map --map "$map_dir" "$path" --tests
opp_show_test_map --map "$map_dir" "$path" --line "$line"
```

`--tests` lists tests linked to recorded functions, NED types, INI sections, or data in the file. To find tests affected through header includes, use `opp_select_tests` on the change. `--line` counts runs of the containing C++ function and lists the associated tests by kind. Check their configuration, stimulus, and assertions for the input or branch in question.

## Inspect published coverage

- Inspect C++ line and branch hit counts in the HTML report. Read `commit` from the companion Pages summary before matching the line numbers to source. [HTML report](https://inet-framework.github.io/coverage/) · [Pages summary](https://inet-framework.github.io/coverage/summary.json)
- Use `history.jsonl` for report-to-report trends. Compare counts and denominators before explaining percentage-point changes. [Coverage history](https://github.com/inet-framework/coverage/blob/master/history.jsonl)

The Pages summary gives `hit` and `found` counts by file, area, and suite. Query one repository-relative source file directly.

```sh
curl -fsS https://inet-framework.github.io/coverage/summary.json |
  jq --arg file "$path" '{commit, date, file: .files[$file]}'
```

A zero hit count describes the recorded runs. A missing file or metric means the report provides no measurement for it. Check the report scope and the active coverage workflow for exclusions and contributing suites. Use an assertion or a direct observation to establish the behavior under review. When the task requires coverage of the candidate revision, use that checkout's workflow and the [opp_repl coverage guide](https://github.com/omnetpp/opp_repl/blob/main/doc/coverage.md) to measure it locally.
