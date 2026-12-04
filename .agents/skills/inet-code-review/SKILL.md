---
name: inet-code-review
description: Independently review an INET or OMNeT++ diff, branch, or pull request for actionable defects and regressions with read-only source access.
---

# INET code review

Follow [project-guidance-discovery.md](../../references/project-guidance-discovery.md) to the checkout's correctness review procedure. For a branch or pull request, also follow its series review route. Use the exact reviewed base and head or the explicit staged, unstaged, and untracked scope. Source, configuration, tests, baselines, and exception or seal records are read-only. Focused builds, tests, and simulations can produce their normal generated and diagnostic artifacts.

## Inspect the changed contract

Select references by effective behavior, including configuration-induced changes.

- [C++](references/general-cpp-review-checks.md) for APIs, ownership, callbacks, and algorithm boundaries.
- [OMNeT++](references/omnetpp-review-checks.md) for events, initialization, messages, signals, NED, INI, MSG, and determinism.
- [INET](references/inet-review-checks.md) for packet and tag contracts, protocol integration, queues, serializers, and lifecycle operations.
- [IEEE 802.11](references/ieee80211-review-checks.md) for Wi-Fi behavior and capabilities. Use `ieee-standards` to establish the revision and normative clause.

The `RP-*` labels index correctness probes. Establish a reachable trigger, the violated contract, the consequence, and the connection to the diff. Check that any proposed safeguard addresses behavior the actual callee or supported extension permits. Use `inet-ned-ini-analysis` for effective types and values. When the claim involves production behavior, check that the test reaches the intended caller and input. For tests that allocate `Packet` or `cMessage`, check cleanup before interpreting leak reports. Pick the owning verification skill when execution can resolve a concrete question.

When evidence for a changed branch is unclear, use the [published coverage reports and test map](../../references/coverage-repository.md) to narrow the search to relevant fixtures. Read their assertions or run a targeted probe to establish what they verify.

See [INET-specific traps](references/common-agent-pitfalls.md), [bug-pattern examples](references/bug-pattern-examples.md), and the [Block Ack](references/example-review.md) and [lifecycle](references/example-review-lifecycle.md) reviews for domain examples.

## Run the compliance pass and report

Run the project's canonical checklists after the independent correctness pass and apply the current exception ledgers. Link a checklist result to an already reported correctness finding when they share one mechanism. Treat unavailable verification as a coverage gap, and use the project's decision-question category for genuine unresolved rule conflicts. If the implemented behavior is correct and a separate handoff misdescribes it, report the description error as such. Follow the active procedure's finding threshold, severity basis, and report order.
