---
name: inet-protocol-tests
description: Run INET protocol suites under tests/protocol with opp_run_protocol_tests and OMNeT++ opp_test. Use for test selection, execution, generated builds, shared protocoltest library failures, and expected-result interpretation. Do not use for unit/module tests, statistical baselines, or general regression design.
---

# Run INET protocol tests

Use the checkout's gate and standard-derived testing guides for mode, build freshness, evidence records, and eligibility for expected failures. For tests from an implementation plan, check the project map's series and testing rules for required companion artifacts. See [project guidance discovery](../../references/project-guidance-discovery.md).

## Check the active implementation

The current `inet.opp` selects direct children of `tests/protocol/` as suite roots. The runner discovers `.test` files recursively and excludes generated `work/` directories. New suites need no manual registration. Inspect the active `inet.opp` for the suite and support-library settings, `.github/workflows/protocol-tests.yml` for CI setup, and installed `opp_repl.test.opp` for generation and result parsing.

## Prepare the environment and library

Run from the INET root with `--load . -p inet`. If the checkout has no `inet.opp`, use `--load @opp -p inet` with `INET_ROOT` pointing at it. The runner builds INET by default. Use `--no-build` with current INET binaries for the requested mode. Support libraries and test executables can still build. See [command execution](../../references/command-execution.md).

## Select and run tests

For a diff-based run, use the protocol map to preview the affected test files. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

```bash
# One test
opp_run_protocol_tests --load . -p inet -m debug -w wifi -f 'N_BlockAck\.test$'

# Tests under the 802.11n subdirectory
opp_run_protocol_tests --load . -p inet -m debug -w wifi -f '/11n/'
```

`-w` matches the test folder, suite root, or source directory. Use `-w '^tests/protocol/wifi$'` for an exact suite match. `-f` matches the full discovered `.test` path. Both search regexes. Omit `-f` to select the whole suite, and omit both filters for the full category. Use `--dry-run` to check selection.

## Understand generated builds and support libraries

For a test without a `%testprog` directive, the pipeline is:

```text
opp_test gen → opp_makemake → make MODE=<mode> → opp_test run
```

Generation extracts these tests into `<suite>/work/<test-basename>/`, even if the source `.test` lives in a nested directory. Compilation links against INET with the mode's library suffix (`_dbg` for debug). If nested tests with identical basenames interfere, inspect this shared output location.

A `%testprog` directive selects an external test program. The runner generates the test files but skips `opp_makemake` and compilation of a test executable. It extracts these tests into `<source-directory>/work/<test-basename>/`. For example, a nested TCP test with `%testprog` uses its source directory's `work/`, not the suite root's `work/`.

If `opp_test --help` fails in `OppFormatter._format_actions_usage` on Python 3.14, read the active installation's argument definitions directly:

```sh
rg -n 'parser\.add_argument\(' "$OMNETPP_ROOT/python/omnetpp/test.py"
```

`opp_test` supports `gen`, `run`, and `check`. Look for generated `test.out` and `test.err` under `work/` and copy them before rerunning. Use `--keep-output all` when the `opp_repl` wrapper lists `all` as a supported value. Older wrappers reject that option. Use the wrapper's `--log-file` for command logs and `--result-file` for a JSON report when available.

The current `inet.opp` selects `tests/protocol/lib` and library name `protocoltest` for protocol suites. The runner builds that support library before execution, including with `--no-build`. Inspect the loaded description when the support library differs. Preserve generated diagnostics before another run; the runner clears test work directories before execution.

Run one protocol runner at a time per worktree when invocations share generated test directories or the support library. This includes overlapping filters and debug/release reruns. A second runner can remove `work/<test>/test.out` while the first is reading it. If this happens, let the writers finish and rerun the affected selection on its own. Use separate worktrees for parallel comparisons that need independent generated output.

## Diagnose and report results

Rerun the failing selection serially with command logging:

```bash
opp_run_protocol_tests --load . -p inet -m debug -w wifi -f 'N_BlockAck\.test$' \
    --no-concurrent -l INFO -L INFO --log-file protocol-blockack.log
```

Identify the first failed stage: environment/selection, INET library freshness, shared support build, `opp_test gen`, `opp_makemake`, test compilation, or `opp_test run` assertions. Generation and compilation errors do not establish a protocol behavior failure. Inspect the `.test` checks and generated stdout/stderr for runtime mismatches.

The runner parses `Aggregate result` from `opp_test`. A source marker `%# expected-result: FAIL` declares an expected failure. A successful command can include those cases. Apply the project's failure-classification and baseline-change procedures for marker or expected-output changes.

Populate the project's evidence record with the selected `.test` paths and counts, per-test observed/expected outcomes, failed pipeline stage, and log/generated-artifact paths. The existing unit/module verification normalizer is not a protocol adapter; do not label protocol output as unit or module evidence.

For parent/commit controls and their evidence, use `inet-regression-testing`.
