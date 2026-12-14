---
name: inet-agent-orchestration
description: Route delegated OMNeT++/INET planning, implementation, diagnosis, and independent review to the appropriate specialists.
---

# INET agent orchestration

Use [project guidance discovery](../../references/project-guidance-discovery.md) for planning, protection, and verification requirements.

## Decide whether to delegate

Handle bounded work directly, including simple searches, retrieval of a known clause and established test commands. Delegate when requested, when independent review is required, or when a specialist can resolve a material uncertainty or parallel work can save time with little duplication. Select only the rows below that answer open questions.

The lead owns the decision and assigns work one level deep. Ask specialists to return follow-up questions to the lead. Give each a distinct question, relevant paths and revision, write boundaries, and a concise evidence request. Share relevant observations instead of copying whole logs or conversation histories. Preserve requested independence, fresh contexts, model and effort.

Reuse a specialist for related follow-ups unless independence requires a new context. Accept supported results and investigate gaps or conflicts. After a correction, recheck affected claims and dependencies while preserving required review coverage. Stop dispatching once the evidence satisfies the task and applicable checks.

## Assign specialists

| Question or deliverable | Specialist |
| --- | --- |
| Cross-file ownership, architecture, or effective NED/INI | `inet-navigator` |
| Normative Wi-Fi behavior or MAC/PHY model divergence | `inet-wifi-specialist` |
| Runtime mechanism, timing, packet loss, crash, or hang | `inet-simulation-detective` |
| Bounded production change with an established behavior contract | `inet-implementer` |
| Regression design, reproduction or assessment of test coverage | `inet-regression-guard` |
| Metric selection, run comparison, uncertainty or plots | `inet-results-analyst` |
| Exact inventory or filtering of existing artifacts, including specified scalar values | `inet-evidence-miner` |
| Independent plan or implementation review, or formal architecture/sealing verdict | `inet-reviewer` |

Check the [active runner and installed skills](references/platform-bindings.md) before dispatch. A partial deployment can omit specialists. Keep the evidence miner's assignment to observations and give causality or normative questions to the relevant specialist.

## Control cost

Start with the registered defaults. Supply missing evidence before escalating a consequential unresolved question. Limit escalation to that question and respect the runner's capabilities and budget.

Before scaling a large batch, pilot representative cases and check quality and measured usage against the remaining allowance or authorized budget. Verify billing controls before paid work. Stop at the allowance limit unless credit use is authorized. If usage is unavailable, report the gap and avoid claiming savings. Under a hard budget, pause before scaling if the remaining allowance cannot be verified, unless another authorized, enforceable limit bounds the work. Track completed items and retry only missing or failed work. Follow the task skill's specific pilot and review instructions.

## Implementation plan handoffs

- Share the checkout revision and relevant local changes. For uncertain ownership, ask the navigator for the production caller, effective configuration and owner. For uncertain verification, ask the regression guard to tie the proposed stimulus and observations to that path and identify the expected before/after result.
- The lead reconciles the evidence into one draft. For independent review, supply the exact draft, checkout and applicable plan checklist. Include commit dependencies and any reviewer documents required for protocol commits.

## Implementation and review handoffs

- Give the implementer the verified mechanism, effective configuration, owner, and verification claim from `inet-code-authoring`.
- Give verification the exact configuration, run or seed, and loaded library when they determine the result. If traces and source disagree, reconcile the revision, effective model, loaded library, and observation boundary before revising the contract.
- Use `inet-code-review` for correctness and `inet-architectural-requirements` for formal compliance. Establish intentional model divergence through documented behavior or an approved design decision.
