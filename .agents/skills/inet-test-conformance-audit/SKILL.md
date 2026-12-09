---
name: inet-test-conformance-audit
description: Audit existing INET tests against protocol standards and assess the model-specific regressions they check. Judge each assertion under its effective fixture conditions and observation boundary. Use for black-box conformance reviews and per-test audit reports.
---

# INET test conformance audit

Ask whether a specific assertion correctly checks a specific requirement under the fixture's conditions. Judge the assertion at the boundary it observes. A correct narrow check gets credit for its scope.

1. **Freeze the inventory.** Pin the INET checkout and full revision. Identify what the user counts as a test (file, case, or configuration) and which model profiles and standard editions are in scope. Use the same revision for the test, shared harness, and configuration. Discover the applicable derivation and evidence routes through [project guidance discovery](../../references/project-guidance-discovery.md). Include tests by behavior as well as by filename when auditing a protocol family. Record exclusions and explain how compound test files are counted.
2. **State the requirement independently.** Find the primary normative source and follow its definitions, exceptions, edition changes, and capability or negotiation conditions. State the role, trigger, preconditions, and required observable result. A permission, recommendation, illustrative vector, or unsupported optional feature needs separate treatment. For Wi-Fi, load `ieee-standards` and use the [Wi-Fi checks](references/wifi.md).
3. **Read the executable check.** Identify the actual stimulus, comparison, and observation site. Resolve the relevant INI/NED precedence and parameter values with `inet-ned-ini-analysis`. Check the test harness semantics, configuration variants, and whether a shared helper bypasses the production behavior or supplies both result and expected value. Trace only enough production code to establish the observation boundary. The implementation is not the source of the expected result.
4. **Try to falsify the check.** Identify a concrete violating execution that would still pass, or a permitted execution that the test would reject. Check for a positive witness of the trigger, correlated identities across events, meaningful timing and absence windows, and assertion paths that may run zero times. Where appropriate, verify a counterexample with a controlled run or perturbation in an isolated worktree. Record runtime evidence and static conclusions separately. An expected failure, green regression, or changed fingerprint does not decide conformance.
5. **Record and reconcile.** Classify independently meaningful assertion groups using the [verdict and reporting guide](references/reporting.md). Include pinned file and line evidence, the effective fixture, and a standard clause or alternative oracle. Preserve mixed findings within one file. Reconcile conflicting findings using the source and standard, and account for every selected file, including pending and blocked reviews.

For each assertion outside the audited standard, apply the [regression assessment](references/regression-review.md). Record the intended contract, whether the assertion checks it correctly, and the practical regression it detects. Keep both judgments alongside the conformance verdict.

For multi-file reviews, write the inventory and start the report early. Use the [report renderer](scripts/render_audit.py) for validated records, counts, and matching verdict colors. For an independent review per test or model/usage constraints, apply the [review execution guide](references/execution.md). Use the requested model, effort, and independence level. Keep concurrency within the available runner's limits.

Use the checkout's scoped runner guidance when runtime evidence is needed. Use `inet-regression-testing` to design follow-up tests and `inet-code-review` for a general code diff review.
