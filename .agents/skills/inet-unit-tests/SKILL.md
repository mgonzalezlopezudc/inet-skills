---
name: inet-unit-tests
description: Run focused INET C++ unit tests or OMNeT++ module tests. Use for the required build, test selection, execution, diagnosis, and result reports. This includes IEEE 802.11 HE coverage.
---

# Build and run INET unit tests

Use the checkout's gate guidance for scope, mode, and build freshness. See [project guidance discovery](../../references/project-guidance-discovery.md) and [command execution](../../references/command-execution.md).

For a diff-based run, select with the map for the `unit` or `module` kind. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

Run from the INET root. Set `case_regex` for the runner's `.test` paths. On checkouts without `inet.opp`, use `--load @opp -p inet` with `INET_ROOT` pointing at that checkout.

```sh
opp_run_unit_tests --load ./inet.opp -p inet -m debug -f "$case_regex"
opp_run_module_tests --load ./inet.opp -p inet -m debug -f "$case_regex"
```

`--no-build` skips the INET build. Test executables and support libraries can still compile. Use the flag with a current INET library in the selected mode.

Classify the first failure as INET-library build, test-executable build, runner/setup, or test assertion. Record the executed-case count and the failed case. A zero-case selection is `NOT_RUN`. A setup failure provides no evidence about the behavior under test.

Generated `test.out` and `test.err` live under the test folder's `work/` directory. See [native test reruns](../../references/command-execution.md#rerun-a-native-omnet-test) for output retention and Python 3.14 help failures.

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `unit` or `module`.
