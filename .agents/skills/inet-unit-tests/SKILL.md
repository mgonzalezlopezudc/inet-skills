---
name: inet-unit-tests
description: Run focused INET C++ unit tests or OMNeT++ module tests. Use for the required build, test selection, execution, diagnosis, and result reports. This includes IEEE 802.11 HE coverage.
---

# Build and run INET unit tests

Use the checkout's gate guidance for scope, mode, and build freshness. See [project guidance discovery](../../references/project-guidance-discovery.md) and [command execution](../../references/command-execution.md).

For a diff-based run, select with the map for the `unit` or `module` kind. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

Run from the INET root. These examples select the local `inet.opp` and one regex per runner. Combine names in the regex when testing more than one case. Omit `-f` for a full category run without change selection. On checkouts without `inet.opp`, use `--load @opp -p inet` with `INET_ROOT` pointing at that checkout.

```sh
opp_run_unit_tests --load . -p inet -m debug -f '(First|Second|Third).*\.test'
opp_run_module_tests --load . -p inet -m debug -f '<directly-related-filter>'
```

`--no-build` skips the INET build. Test executables and support libraries can still compile. Use the flag with a current INET library in the selected mode.

Classify the first failure as INET-library build, test-executable build, runner/setup, or test assertion. Record the executed-case count and the failed case. A zero-case selection is `NOT_RUN`. A setup failure provides no evidence about the behavior under test.

Generated `test.out` and `test.err` live under the test folder's `work/` directory. For a Python 3.14 failure in `opp_test --help`, see the generated diagnostics section of `inet-protocol-tests`.

For a machine-readable handoff, use the skill-suite adapter `.agents/scripts/normalize_verification.py --runner unit` or `--runner module` on the raw output, with the command, mode, filter, exit status, and artifact paths.
