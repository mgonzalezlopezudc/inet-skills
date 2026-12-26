# INET command execution

## Load the environment in the command that uses it

On this host, use `$HOME/omnetpp` for builds, simulations (including Qtenv), standalone LLDB, tests, chart exports and all other commands that run without the IDE. [Run IDE-dependent commands](#run-ide-dependent-commands) separately. On other hosts, use the checkout's configured installation.

If the INET checkout has a trusted `.envrc` for the selected installation, source it from the checkout root in the same shell as the tool command.

```bash
source ./.envrc && command -v opp_run opp_run_dbg inet
```

If `.envrc` is missing or selects a different installation, run from the target INET root. Adjust the path on other hosts.

```bash
export OMNETPP_ROOT="$HOME/omnetpp"
source "$OMNETPP_ROOT/setenv" -q && source ./setenv -q
```

Source the setup before enabling `set -u`. Current setup scripts read optional variables that can be unset. Verify `INET_ROOT` and the executable paths after switching worktrees or installations.

For a separate `opp_repl` source checkout, activate the compatible Python environment containing its dependencies if needed, then source the runner checkout's `setenv`. Adding only the runner's `bin` to PATH can find a wrapper that imports an older installed `opp_repl`, or fails to import it. Check the executable and imported module in the same shell.

The OMNeT++ virtual environment can lack `yaml` or `jsonschema` even when it runs simulations. For a checkout gate that starts `python3` via PATH, `PATH="/usr/bin:$PATH"` can select system Python for that gate after its imports pass.

## Run IDE-dependent commands

Use `$HOME/omnetpp-6.5` for the IDE launchers (`omnetpp`, `opp_ide`), Eclipse applications such as `opp_neddoc`, and tools that need IDE plug-ins. This includes headless invocations. Check what a script or make target launches and isolate only the IDE step.

Run the following Bash function in the shell that will invoke the tool. Its subshell keeps the regular environment intact. Skip the checkout's `.envrc` inside it because that file selects the regular installation.

```bash
run_omnetpp_ide_tool() (
    export OMNETPP_ROOT="$HOME/omnetpp-6.5"
    if [[ ! -d "$OMNETPP_ROOT" ]]; then
        export OMNETPP_ROOT="$HOME/omnetpp-6.5.0"
    fi
    [[ -d "$OMNETPP_ROOT/ide/configuration" ]] || {
        echo "Missing OMNeT++ 6.5 IDE under $OMNETPP_ROOT" >&2
        exit 1
    }
    source "$OMNETPP_ROOT/setenv" -q || exit 1
    "$OMNETPP_ROOT/bin/$1" "${@:2}"
)

# From the project root, generate NED documentation outside the checkout.
doc_output=$(mktemp -d) && run_omnetpp_ide_tool opp_neddoc -o "$doc_output" "$PWD"
```

## Read build and test logs

Use `tail -n 20 debug.log release.log` to check several logs. On hosts with uutils 0.10.0, `tail -20` works with one file and can fail when a second file or an expanded glob supplies more names.

## Patch several locations in one file

In the Codex `tools.apply_patch` wrapper, group all hunks for a file under one `*** Update File:` header. Repeating the path in a second operation can fail even when the standalone patch command accepts it.

## Inspect launcher arguments

Run `inet --debug --printcmd` from the scenario directory with the reproduction arguments to inspect the runner, library and NED paths. When invoking the runner directly or through LLDB, pass the entire semicolon-separated `-x` exclusion list as one quoted argument. The printed command can leave that value unquoted.

## Check the active opp_repl runner

Before a map-based run or when `inet.opp` uses `sim_time_limits`, load a runner compatible with the checkout's workflow. Set `runner` to the suite executable and check resolution after loading the environment:

```sh
command -v "$runner"
python3 -c 'import sys, opp_repl; print(sys.executable, opp_repl.__file__)'
"$runner" --help
```

Check the suite runner for `--changes` and `--test-map` before using map-based execution. If the CLI lacks these flags or rejects `sim_time_limits`, load the workflow's runner revision before retrying. Keep the project recipe and change-selection scope intact.

Run from the INET root with `--load ./inet.opp -p inet`. If the checkout has no recipe, use `--load @opp -p inet` with `INET_ROOT` pointing at it. Loading a directory reads every `*.opp` there, including temporary verification recipes. For serial diagnosis, use `--no-concurrent`. The current suite runners do not expose `--num-workers`.

Use the mode required by the checkout. `--no-build` skips the INET build and requires a current library for that mode, even for dry runs that load the library during discovery. Unit, module and protocol runners can still compile support libraries and test programs.

Configuration discovery can read unrelated INIs before applying the case filter, even in a dry run. For `Unknown configuration option: unused-entry-check`, check the OMNeT++ version actually used by the runner. Switch to the checkout's compatible toolchain and matching INET library before retrying.

When change selection parses NED, ensure `opp_nedtool` exists in the selected OMNeT++ installation before starting the selector. A partial OMNeT++ build can provide utilities without it. Use the active workflow's `nedxml` build step if the tool is missing.

## Rerun a native OMNeT++ test

If `opp_test --help` fails in `OppFormatter._format_actions_usage` on Python 3.14, read the active installation's argument definitions:

```sh
rg -n 'parser\.add_argument\(' "$OMNETPP_ROOT/python/omnetpp/test.py"
```

After `opp_test gen` and the test build, pass the same `-w` directory used for generation and the absolute path to the built test program. Send simulator flags via `-a … --`. A bare `-n` is parsed by `opp_test`. An explicit NED path needs `.` when the test extracts NED into its run directory.

When moving a generated test to a scratch directory, preserve its relative INI includes and auxiliary NED roots. For example, `../../ini/_ac.ini` in a fixture generated to the Wi-Fi suite's `work/<test>/` resolves back into that suite. Copying just the generated test directory breaks that include.

```sh
opp_test run -w "$test_work" -p "$test_program" \
  -a -n ".:$INET_ROOT/src" -- "$test_file"
```

For a feature profile, also pass `-x "'$ned_exclusions'"` inside the `-a … --` arguments, using the semicolon-separated exclusions from the active profile. The inner quotes keep the list intact when `opp_test` constructs the child shell command.

For wrapper runs, check the exact runner's help before adding `--keep-output all`. If the option is absent and you need output from expected results, use the native test commands with an isolated work directory.

## Diagnose access failures

An unreadable external Git directory can make a linked checkout report `fatal: not a git repository`. The worktree's `.git` file identifies that directory. A read-only Git directory can allow `git status` while blocking an index or ref write. Check the resolved tool, Git directory, or `statistics`/`media`/`standards` path that the command actually needs. For confirmed access restrictions, use an accessible checkout or artifact, or the execution host's approval mechanism when the action is authorized and needs broader access.

Create a clean verification worktree on its destination filesystem with `git worktree add --detach "$destination" "$ref"`. Moving an existing worktree across mounts can fail with `Invalid cross-device link`. If a runner needs baselines at a specific relative path, a free path can link to an existing pinned worktree. Verify the resolved checkout and SHA with `git -C "$baseline_path" rev-parse --show-toplevel HEAD`. Isolate writable chart outputs because the chart runner can export beside the reference images.

## History execution logs

Keep a resumable execution log outside the checkout or in an ignored directory. Before using `ai-logs/executions/`, confirm that `git check-ignore -q -- "$log_path"` succeeds for the intended file. Local exclusions vary across clones, and change-based selection includes unignored untracked files. Link lengthy initial analysis from the log.

## Compare and update baselines

Follow the checkout's baseline procedure. Record the reference revision and local edits. Hold the reference and environment fixed across a source comparison. Obtain approval for exact expectation changes before replacement. Use the approved selectors, mode and simulation arguments, inspect the diff and rerun the same scoped tests. Publication requires separate authorization.

## Resolve the pinned baseline

Follow [comparison and update controls](#compare-and-update-baselines) and run the resolver in a task-owned worktree. Set `target` to the integration target ref and `kind` to `statistical` or `chart`. You can omit `--target` when the runner's default (typically `origin/HEAD` or `origin/master`) matches.

```sh
opp_checkout_test_baselines --load ./inet.opp -p inet --target "$target" "$kind"
```

If the resolver reports no merge base, verify the target ref first. For a shallow clone, fetch enough ancestry for the source and target to find their merge base. Verify the resulting baseline revision before comparison.

## Check for a sparse baseline file

When a reference is missing on disk after baseline checkout, use the repository-relative file path as `reference`. Check the expected baseline SHA before looking for the file.

```sh
git -C "$baseline_repo" cat-file -e "HEAD:$reference"
git -C "$baseline_repo" ls-files -t -- "$reference"
```

An `S` entry means skip-worktree. In a task-owned baseline checkout, materialize the pinned file if it is absent on disk:

```sh
test ! -e "$baseline_repo/$reference" &&
  git -C "$baseline_repo" restore --ignore-skip-worktree-bits \
    --source=HEAD --worktree -- "$reference"
```

Retain diagnostics before reapplying sparse checkout. If the reference is absent from the pinned commit, report it as missing baseline evidence.

## Check the active CLI

Use the checkout's gate guide and the active script's usage. Range and scope syntax differ among neighboring gates.

| Gate | Arguments |
| --- | --- |
| `check-architecture.sh` | Optional positional subtree |
| `check-naming.sh` | `--base "$base"` and optional positional subtree. Run from the checkout being checked. |
| `check-source-seals.sh` | `--base "$base" --head "$head"` for a committed comparison, `--diff` for local edits |
| `check-baselines.sh` | Positional `"$base..$head"` and optional repeated `--baseline-repository KIND=PATH` |

For unpublished pins, append `--baseline-repository statistical=statistics --baseline-repository chart=media` to check the local clones. This verifies local history only. Omit those overrides to check availability in the repositories named by `inet.opp` at the base revision.

## Normalize a test run

Set `adapter` to the skill-suite's `.agents/scripts/normalize_verification.py`, and `runner` to `unit`, `module`, `fingerprint`, or `opp_repl`. Pass the console log as `input` and the test command's exit code. Keep any runner JSON as a separate artifact.

```sh
python3 "$adapter" --runner "$runner" --input "$log" --command "$invocation" \
  --working-directory "$workdir" --exit-code "$status" --output "$report"
```

Attach scope, mode, configuration, run, seed, and artifact paths when applicable. Pass a number or quoted iteration-variable filter with `--run`. Use `--run-filter` to preserve a numeric-looking string. For baseline changes, pass the recorded expectation and approval. Use an interpreter with `jsonschema`.

## Run the standards processor

In a linked worktree, resolve the installed command and run the skill examples from the processor checkout. In a standalone package, use the package root.

```bash
processor=$(command -v process-standards) && cd "$(dirname "$(realpath "$processor")")/.."
```

Use absolute archive and output paths. Keep shared indexes read-only during lookup. Build refreshed indexes in a fresh scratch directory.
