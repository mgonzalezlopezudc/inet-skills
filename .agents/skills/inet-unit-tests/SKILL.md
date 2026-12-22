---
name: inet-unit-tests
description: Run focused INET C++ unit tests or OMNeT++ module tests. Use for the required build, test selection, execution, diagnosis, and result reports. This includes IEEE 802.11 HE coverage.
---

# Build and run INET unit tests

Use the [checkout's gate guidance](../../references/project-guidance-discovery.md) for scope, mode and build freshness.

For a diff-based run, select with the map for the `unit` or `module` kind. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

[Check the runner, recipe and library](../../references/command-execution.md#check-the-active-opp_repl-runner). Set `case_regex` for the runner's `.test` paths.

```sh
opp_run_unit_tests --load ./inet.opp -p inet -m debug -f "$case_regex"
opp_run_module_tests --load ./inet.opp -p inet -m debug -f "$case_regex"
```

For assertion failures use `omnetpp-fixture-review` to check the effective fixture and build mode.

Classify the first failure as INET-library build, test-executable build, runner/setup, or test assertion. Record the executed-case count and the failed case. A zero-case selection is `NOT_RUN`. A setup failure provides no evidence about the behavior under test.

Generated `test.out` and `test.err` live under the test folder's `work/` directory. See [native test reruns](../../references/command-execution.md#rerun-a-native-omnet-test) for output retention and Python 3.14 help failures.

For a machine-readable handoff, [normalize the console log](../../references/command-execution.md#normalize-a-test-run) with runner `unit` or `module`.
