# C++ contract checks

Use the relevant probes with the active project's correctness and architecture procedure.

## API and dispatch

- **[RP-CPP-API-SIGNATURE-ENUM]** Trace a changed signature or enum through overrides, default implementations, switches, serializers, and generated or external consumers.
- **[RP-CPP-VIRTUAL-DEFAULTS]** Compare virtual default arguments at each static call type. Dynamic dispatch selects the implementation while the caller supplies the default.
- **[RP-CPP-DISPATCH-WIDENING]** Identify newly admitted derived types and check overlapping runtime type tests in most-derived-first order.
- **[RP-CPP-API-OUTCOMES]** Check which distinctions callers need among empty, missing, invalid, and unsupported results. Verify assertions against inputs and event orderings permitted by the public API.

## Ownership and callbacks

- **[RP-CPP-OWNERSHIP-TRANSITIONS]** Identify ownership across callbacks and returns, including ignored results. For a borrowed value stored for later use, locate its destruction and the latest permitted access.
- **[RP-CPP-OWNERSHIP-DISPOSITION]** For each execution path, determine whether ownership is retained, transferred, or ended by deletion.
- **[RP-CPP-CALLBACK-REENTRANCY]** Inspect actual implementations and permitted extensions for reentrancy. If a callback can erase the current item, replace pending state, or destroy the target, trace the subsequent accesses and the cleanup owner.
- **[RP-CPP-ATOMIC-STATE]** Publish consistent state before synchronous observers run. If a completion callback can install a new request, detach the completed request before notification when the contract permits it.

## State and algorithms

- **[RP-CPP-STATE-GENERATIONS]** Establish whether a completion can survive cancellation or replacement. Use the existing identity and cancellation guarantees to decide whether stale work needs a generation check.
- **[RP-CPP-FINITE-PROGRESS]** A nonterminal retry needs to consume input, advance state, or wait for an event that can occur. Check synchronous retries when a provider remains unavailable.
- **[RP-CPP-NUMERIC-BOUNDARIES]** Check narrowing and signedness across unit conversions, sentinels, and cyclic order boundaries.
- **[RP-CPP-QUERY-PURITY]** A repeated, skipped, or reordered query may expose a hidden insertion or resource consumption.
- **[RP-CPP-RESOURCE-BOUNDS]** Assess growth under identifier or traffic churn using the supported lifetime and cleanup guarantees.
