---
name: inet-code-authoring
description: Implement INET C++, NED, MSG, INI, and test changes with a pre-write behavior contract and focused verification. Use for fixes, features, and refactors.
---

# INET code authoring

Use [project-guidance-discovery.md](../../references/project-guidance-discovery.md) to find the contribution procedure, protection, and test rules. Resolve protection before editing. If implementation follows a plan, use its assigned artifacts and check changes to commit boundaries against the current series and testing rules.

## Define the implementation contract

Before editing, establish the invariant, its owner, the effective production entry point and configuration, affected consumers and artifacts, and the direct verification. Reuse an existing plan or assignment when it supplies these facts for the current tree. A bounded fix can use a short explanation. Expand it for interactions among owners, event boundaries, or changed contracts. Include applicable refusal, timeout, cancellation, retry, and stop/start paths, as well as identity, units, and wrap semantics. Verify any existing test selector. For a proposed test, specify the trigger, production path, and expected result until the test exists.

Use the relevant [C++](../inet-code-review/references/general-cpp-review-checks.md), [OMNeT++](../inet-code-review/references/omnetpp-review-checks.md), [INET](../inet-code-review/references/inet-review-checks.md), and [Wi-Fi](../inet-code-review/references/ieee80211-review-checks.md) references for the changed contracts. The `RP-*` prompts help trace concrete paths. Use `ieee-standards` for normative Wi-Fi behavior. For a wide behavior-preserving edit, use [mechanical migrations](references/mechanical-migrations.md). See the [queue-drain example](references/example-contract.md) for identifying an uncovered caller.

## Implement and verify

- For each changed packet API path, trace when `Packet *` ownership transfers through `take`, `drop`, `send`, deletion, or the provider's return contract. Chunk `Ptr` ownership has a separate lifetime.
- Compare the highest initialization stage used by the class with the effective inherited `numInitStages()` before adding an override.
- Derive state distinctions and lifetimes from supported callers and event ordering. Trace whether cancellation permits stale completion before introducing a generation counter. Preserve absolute versus relative simulation time and the owner of conversions between model values and wire units.
- If the required scope grows, update the affected contract, protection, and verification before editing new paths. Resolve an expanded permission or ownership boundary with the user or parent when applicable.
- Check the resulting diff against the contract. Run verification through the owning test or diagnostic skill. For an integration claim, verify the intended production caller and inputs alongside any helper coverage. State any direct coverage gap and identify proposed checks separately from executed ones.

Use the active project's handoff format. Include the verification mode, selectors, statuses, and artifacts needed to reproduce the result. Apply separate correctness review when the project procedure or assignment requires it.
