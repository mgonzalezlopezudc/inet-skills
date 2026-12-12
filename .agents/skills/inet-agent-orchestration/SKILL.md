---
name: inet-agent-orchestration
description: Route delegated OMNeT++/INET planning, implementation, diagnosis, and independent review to the appropriate specialists.
---

# INET agent orchestration

Use [project guidance discovery](../../references/project-guidance-discovery.md) for planning, protection, and verification requirements.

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
| Independent plan or implementation review, or formal architecture/sealing verdict | `inet-reviewer` |

See [platform bindings](references/platform-bindings.md) for runner selection. Keep the evidence miner's assignment to observations and give causality or normative questions to the relevant specialist.

## Implementation plan handoffs

- Give specialists the same checkout revision and relevant local changes. Ask the navigator for the production caller, effective configuration, and owner. Ask the regression guard to tie the proposed stimulus and observations to that path and identify the expected before/after result.
- Give the independent reviewer the exact draft, checkout, and applicable plan checklist. Include commit dependencies and any reviewer documents required for protocol commits.

## Implementation and review handoffs

- Give the implementer the verified mechanism, effective configuration, owner, and verification claim from `inet-code-authoring`.
- Give verification the exact configuration, run or seed, and loaded library when they determine the result. If traces and source disagree, reconcile the revision, effective model, loaded library, and observation boundary before revising the contract.
- Use `inet-code-review` for correctness and `inet-architectural-requirements` for formal compliance. Establish intentional model divergence through documented behavior or an approved design decision.
