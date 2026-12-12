# INET coverage repository

[GitHub Actions](https://github.com/inet-framework/inet/actions) publishes maps by test kind. [inet-framework/coverage](https://github.com/inet-framework/coverage) publishes a weekly map under `map/` and line and branch coverage reports. Record the INET commit of each artifact used. The weekly `map/header.json` and report `latest.json` can describe different commits.

## Select tests for a change

Run from the INET root. Follow its gate guide for mode, scope, and runner revision. Before fetching maps, verify the loaded runner supports change selection. [Runner preflight](command-execution.md#check-the-active-opp_repl-runner)

For a single commit, set `changes` to that commit and `base` to its first parent. For `A..B`, set `base` to `A`. For `<upstream>...HEAD` or `<upstream>...worktree`, use the merge base of upstream and `HEAD`. The runner reads the current worktree. For a committed target, run from a clean worktree at that commit. Use `worktree` for local edits against `HEAD` or `<upstream>...worktree` to include the branch and its local edits. Store downloaded maps outside the checkout or under an ignored path because worktree selection can inspect untracked map files as changes.

Reuse a suitable local map at the comparison base or fetch a recent one from GitHub Actions. The selector considers changes from the map commit to both ends of the comparison, so an older ancestor can select extra cases. This example compares local edits against `HEAD`.

```sh
changes=worktree
base=$(git rev-parse HEAD) &&
  map_parent=$(mktemp -d) &&
  map_dir="$map_parent/statistical" &&
  GH_TOKEN=$(gh auth token) GITHUB_REPOSITORY=inet-framework/inet \
    _scripts/github/get-test-map.sh statistical-test-map.yml statistical "$base" "$map_dir"
```

For another suite, change the workflow, test kind, and runner together. Chart maps come from `chart-test-map.yml`. Fingerprint, protocol, module, packet, queueing, and unit maps come from their corresponding `<kind>-tests.yml` workflows. Use a disposable destination per kind because the script removes the destination first. The script can fall back to the weekly map or return without a map.

Set the required build mode and baseline as directed by the gate guide. Apply these checks to every map, including a map found by default discovery. Check that the header reports no tracked changes in INET or `opp_repl`, that the INET commit is an ancestor of `base` (shown as `B` by the selector), and that `tests.json` contains the requested kind. A missing kind selects the full suite. If a map check fails, try another map.

```sh
map_commit=$(jq -er 'select(.changed_files == false and .opp_repl_changed_files == false) | .commit' \
  "$map_dir/header.json") &&
  git merge-base --is-ancestor "$map_commit" "$base" &&
  jq -e 'has("statistical")' "$map_dir/tests.json" >/dev/null &&
  opp_select_tests --load ./inet.opp -p inet --changes "$changes" --map "$map_dir" \
    --kind statistical --summary --ignore-environment
```

The standalone selector uses `--map` and singular `--kind`. The suite runner uses `--test-map` and takes its kind from the command name. Remove `--summary` for the selected test list and add `--explain` for per-path reasons. Keep the same change scope and map for preview and execution. When the map is partial or the preview total is `?`, use the suite runner's `--dry-run` with a current build to check actual selection. A filtered map can return a numeric total that covers only its recorded cases.

```sh
opp_run_statistical_tests --load ./inet.opp -p inet -m debug --changes "$changes" \
  --test-map "$map_dir" --ignore-environment -l INFO
```

`--test-map` alone can balance splits by recorded run times. Use `--changes` to enable filtering. Explicit case filters further restrict the map selection. Use the scope in the gate guide for the pre-push run. Run the directly related cases with explicit filters for focused evidence, including new cases. Use direct selectors for speed tests.

`--ignore-environment` suppresses the full-suite fallback for environment warnings, including a dirty map source. Apply it only after the map checks pass. When an environment difference can affect test dependencies, use a matching environment or omit the flag in both preview and execution to keep the conservative fallback. For CI reproduction, follow the workflow's toolchain and flags. Unknown statistical or chart baselines and new C++ include dependencies (rule R6) can also widen selection.

Record the map source and INET commit, comparison range, ignored environment differences, and runner's `Selected N of M` line or full-suite reason. Report execution as `NOT_RUN` for preview-only or zero-case runs.

With selector `--json`, read `.kinds[KIND].selected` as an object keyed by test ID. Check `tests` before counting its keys. An unknown universe can have `tests: null` and an empty `selected` object even though the runner will discover and select cases.

```sh
jq -e '.kinds | to_entries[] | {
  kind: .key, total: .value.tests,
  selected: (if .value.tests == null then null else (.value.selected | length) end),
  fallback: .value.all, probe: .value.probe
}' "$selection_json"
```

If Python can import the compatible runner and its console scripts are absent, invoke `python3 -c 'from opp_repl.main import select_tests_main; select_tests_main()'` with the same arguments. Use `show_test_map_main` for `opp_show_test_map`.

### Map fallbacks

When the CI artifact is unavailable, preview with `--map` omitted to look in the default local map and the coverage checkout configured by `test_map_repository` in `inet.opp`. Discovery can choose a newer map without the requested kind or return the default path when no ancestor qualifies. Validate the directory printed on the `Map:` line, then pass that directory explicitly. To search the weekly map history instead, pass its checkout with `--map "$coverage_repo"`. Reuse an existing checkout or clone to a fresh path.

```sh
git clone --branch master --single-branch --filter=blob:none --no-checkout \
  https://github.com/inet-framework/coverage.git "$coverage_repo"
```

Check for shallow history if no ancestor map is found. If a required map-based gate cannot run, report it as `NOT_RUN` and retain the results of any directly related cases as focused evidence.

### Build a local map

In a clean checkout at the comparison base with a coverage-capable OMNeT++ environment, `opp_update_test_map --load ./inet.opp -p inet --kind statistical` builds and runs the suite in coverage mode and writes `coverage/test-map/map`. Use `-o` for a separate output directory or `--update-from "$old_map"` with an ancestor map and compatible build tables (`build-tables.json.gz`). [Test map guide](https://github.com/omnetpp/opp_repl/blob/main/doc/test_map.md#update-a-map)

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
opp_show_test_map --map "$map_dir" --test "$test_key_regex"
```

`--tests` lists tests linked to recorded functions, NED types, INI sections, or data in the file. To find tests affected through header includes, use `opp_select_tests` on the change. `--line` counts runs of the containing C++ function and lists the associated tests by kind. Check their configuration, stimulus, and assertions for the input or branch in question.

`--test` looks up files used by matching run keys. Use `opp_list_test_outliers "$map_dir" --top 10` to find slow runs in maps that record elapsed times. The numbers are coverage-mode timings. For map maintenance, `opp_check_test_selection` checks whether a selection included the cases with changed results across two full runs. `opp_compare_test_map_runs` compares newly recorded runs against the map at the same source revision. See the [opp_repl test map guide](https://github.com/omnetpp/opp_repl/blob/main/doc/test_map.md).

## Inspect published coverage

- Inspect C++ line and branch hit counts in the HTML report. Read `commit` from the companion Pages summary before matching the line numbers to source. [HTML report](https://inet-framework.github.io/coverage/) · [Pages summary](https://inet-framework.github.io/coverage/summary.json)
- Use `history.jsonl` for report-to-report trends. Compare counts and denominators before explaining percentage-point changes. [Coverage history](https://github.com/inet-framework/coverage/blob/master/history.jsonl)

The Pages summary gives `hit` and `found` counts by file, area, and suite. Query one repository-relative source file directly.

```sh
curl -fsS https://inet-framework.github.io/coverage/summary.json |
  jq --arg file "$path" '{commit, date, file: .files[$file]}'
```

A zero hit count describes the recorded runs. A missing file or metric means the report provides no measurement for it. Check the report scope and the active coverage workflow for exclusions and contributing suites. Use an assertion or a direct observation to establish the behavior under review. When the task requires coverage of the candidate revision, use that checkout's workflow and the [opp_repl coverage guide](https://github.com/omnetpp/opp_repl/blob/main/doc/coverage.md) to measure it locally.
