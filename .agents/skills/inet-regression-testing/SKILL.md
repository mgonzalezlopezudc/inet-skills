---
name: inet-regression-testing
description: Design protocol-neutral INET regression coverage from a behavior claim and deterministic reproduction. Select the test category and direct evidence. Distinguish helper coverage from production-path proof. Define the required seed or parameter scope. Route execution to the relevant test or diagnostic skill. Use a domain specialization for protocol requirements.
---

# INET regression testing

Use the checkout's test category rules and test anatomy to select the kind of evidence that fits the claim. Use its series and testing rules for artifacts assigned by an implementation plan. See [project guidance discovery](../../references/project-guidance-discovery.md).

## Production-path evidence

Tie the case to the changed path and symbol. Use a minimal fixture that reaches the production gate, API, or configuration and observes the claimed outcome. For example, a timer helper can be correct while its caller passes an absolute deadline where a duration is required. Test the caller's expiry time to cover that integration contract.

When looking for an existing fixture to extend, use the [published test map and coverage reports](../../references/coverage-repository.md) to find tests that reached the production function and branches that warrant a probe. Verify that the fixture can drive the required input and assert the behavior.

## Select failure-path probes

Choose applicable probes from the changed mechanism:

- Ownership transfer on refusal or error.
- Callback re-entry that replaces or removes state.
- Timeout followed by late completion.
- Repeated cleanup.
- Mutation of empty, singleton, or multiple-item collections.
- Numeric limits or sequence wrap.
- Two independent peers or flows.

For a protocol regression, use the behavior commit's fixture on that commit and its immediate parent. Confirm that the parent reaches the intended observation and fails for the claimed reason. Report a passing parent as a control or additional coverage, and a fixture that cannot execute on the parent as a limitation. Supply the observed comparison to `inet-pull-request-authoring` for the commit and PR descriptions.

## Seed and parameter scope

Use one fixed seed for a deterministic causal path or a known seeded failure. Record the effective configuration, run, seed, and parameters.

Use a bounded campaign when an identified part of the claim requires more than the fixed reproduction:

- A statistical or probability claim needs repetitions.
- Distinct supported parameter values or event orders exercise different affected behavior.
- Source or runtime evidence suggests that another seed can expose the same failure after the fix.
- The investigation concerns suspected flakiness.

Define the varied parameters or seeds and the failure criterion. Investigate different outcomes under an identical setup as nondeterminism.

## Execution routing

- Use `inet-unit-tests` for filtered unit and module runners.
- Use `inet-protocol-tests` for protocol suites under `tests/protocol`.
- Use `inet-simulation-run` for network and other simulation configurations.
- Use `inet-fingerprint-regression` for unintended trajectory changes. Use a direct assertion to establish correctness of new behavior.
- The `results` profile provides `omnetpp-result-analysis` and `omnetpp-result-plotting` for recorded values and comparative evidence.
- The `wifi` profile adds `inet-80211-regression-testing` for Wi-Fi feature gates and frame-exchange evidence.
