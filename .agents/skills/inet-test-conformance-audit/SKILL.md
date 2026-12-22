---
name: inet-test-conformance-audit
description: Audit existing INET tests against protocol standards and assess the model-specific regressions they check. Judge each assertion under its effective fixture conditions and observation boundary. Use for black-box conformance reviews and per-test audit reports.
---

# INET test conformance audit

Use `simulation-conformance-review` for requirement mapping, counterexamples and gap analysis. For OMNeT++ fixtures apply `omnetpp-fixture-review` within the allowed evidence boundary.

1. Find the checkout's derivation and evidence routes through [project guidance discovery](../../references/project-guidance-discovery.md). For Wi-Fi, load `ieee-standards` and use the [Wi-Fi checks](references/wifi.md).
2. Resolve effective parameters with `inet-ned-ini-analysis`. Check whether helpers bypass the behavior under review. Only when the scope permits implementation inspection, trace enough production code to establish the observation boundary. Derive the expected result independently.
3. When authorized, verify a counterexample with a controlled run or perturbation in an isolated worktree. Expected failures, green regressions and changed fingerprints cannot decide conformance on their own.
4. Use the [verdict and reporting guide](references/reporting.md) for assertion groups. Account for every selected file, including pending and blocked reviews.

For each assertion outside the audited standard, apply the [regression assessment](references/regression-review.md). Record the intended contract, whether the assertion checks it correctly, and the practical regression it detects. Keep both judgments alongside the conformance verdict.

For multi-file reviews, start the inventory and report early. Finish new audits with the [report renderer](scripts/render_audit.py) and `--strict`. For independent reviews or usage constraints, see the [review execution guide](references/execution.md).

Use the checkout's scoped runner guidance when runtime evidence is needed. Use `inet-regression-testing` to design follow-up tests and `inet-code-review` for a general code diff review.
