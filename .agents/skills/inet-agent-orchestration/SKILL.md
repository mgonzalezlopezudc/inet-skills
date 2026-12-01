---
name: inet-agent-orchestration
description: Route delegated OMNeT++/INET implementation, diagnosis, and independent review to the appropriate specialists.
---

# INET agent orchestration

Use [project-guidance-discovery.md](../../references/project-guidance-discovery.md) for the applicable approval, protection, verification, and review requirements. Use this skill when work needs an independent evidence stream, a specialist handoff, or an independent review. An understood local edit or behavior-preserving migration can use `inet-code-authoring` directly.

## Assign specialists

| Question or deliverable | Specialist |
| --- | --- |
| Cross-file ownership, architecture, or effective NED/INI | `inet-navigator` |
| Normative Wi-Fi behavior or MAC/PHY model divergence | `inet-wifi-specialist` |
| Runtime mechanism, timing, packet loss, crash, or hang | `inet-simulation-detective` |
| Bounded production change with an established behavior contract | `inet-implementer` |
| Deterministic regression or focused verification | `inet-regression-guard` |
| Simulation result extraction, comparison, or plots | `inet-results-analyst` |
| Exact inventory or filtering of existing artifacts | `inet-evidence-miner` |
| Independent correctness review or formal architecture/sealing verdict | `inet-reviewer` |

See [platform bindings](references/platform-bindings.md) for runner selection. Assign each specialist a question, inputs, write scope, and evidence to return. Keep decisions and combined conclusions in the parent thread. Assign one owner to a shared production contract or overlapping files. Keep extraction tasks to observations and use a specialist to assess causality or normative meaning.

## Implementation and review handoffs

- Give the implementer the verified mechanism, effective configuration and owner, permitted edit surface, and verification claim from `inet-code-authoring`. Investigate separately when unresolved facts control the edit. A complete initial assignment can include write authority.
- Pass verification the stable diff and behavior claim. Include the exact configuration, run or seed, and loaded artifact when those determine the result. A runner or linkage failure leaves the claim untested. Evidence that changes the mechanism or owner requires a revised contract and reverification of affected claims.
- For a correctness review, give the reviewer the exact patch or range, the claim, and the verification record. Use `inet-code-review`. Use `inet-architectural-requirements` for the applicable source or formal compliance review. Route any correction back to the writer and recheck the finding before closing the review. Apply approval and sealing requirements from the project route.

When source, configuration, and traces disagree, reconcile the revision, effective model, library, and observation boundary. A trace proves what happened in its run. A complete source path can establish that a state transition is impossible in the supported path. For a normative claim, use the applicable standards clause. Establish intentional model divergence through documented behavior or an approved design decision. Architecture and naming exception ledgers cover their own domains.
