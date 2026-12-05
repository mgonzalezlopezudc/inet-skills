# INET command execution

## Load the environment in the command that uses it

If the shell starts fresh for each call and the required tool is absent, load the checkout's setup in the same call. For a worktree without the local `.envrc`, obtain `OMNETPP_ROOT` from the known working checkout's setup. Run the following from the target INET root.

```bash
source "$OMNETPP_ROOT/setenv" && source ./setenv
```

When using an `opp_repl` source checkout, source its `setenv` after this setup.

Check that `INET_ROOT` and the selected executables resolve to the intended checkout and toolchain. The OMNeT++ virtual environment may have `opp_repl` while lacking `yaml` or `jsonschema`. Probe the required imports using the interpreter that will run the command. Use a verified interpreter explicitly for Python scripts. For a checkout gate that starts `python3` through PATH, `PATH="/usr/bin:$PATH"` can select system Python for that gate when its imports pass. Keep the simulation runner in its matching environment.

## Diagnose access failures

An unreadable external Git directory can make a linked checkout report `fatal: not a git repository`. The worktree's `.git` file identifies that directory. A read-only Git directory can allow `git status` while blocking an index or ref write. Check the resolved tool, Git directory, or `statistics`/`media`/`standards` path that the command actually needs. For confirmed access restrictions, use an accessible checkout or artifact, or the execution host's approval mechanism when the action is authorized and needs broader access.

Create a clean verification worktree on its destination filesystem with `git worktree add --detach "$destination" "$ref"`. Moving an existing worktree across mounts can fail with `Invalid cross-device link`. If a runner needs baselines at a specific relative path, a free path can link to an existing pinned worktree. Verify the resolved checkout and SHA with `git -C "$baseline_path" rev-parse --show-toplevel HEAD`. Isolate writable chart outputs because the chart runner can export beside the reference images.

## Check the active CLI

Use the checkout's usage or installed parser for checkout scripts and runner interfaces. For example, the source-seal checker uses `--base "$base" --head "$head"` for a committed range and `--diff` for local edits. Run separate checks if both scopes apply. When a Python wrapper and its CLI expose different options, inspect the installed module path and `inspect.signature` for the targeted function.
