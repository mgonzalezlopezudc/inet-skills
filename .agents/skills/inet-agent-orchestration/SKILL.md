---
name: inet-agent-orchestration
description: Route delegated OMNeT++/INET planning, implementation, diagnosis, and independent review to the appropriate specialists.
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
| Independent plan or implementation review, or formal architecture/sealing verdict | `inet-reviewer` |

See [platform bindings](references/platform-bindings.md) for runner selection. Assign each specialist a question, inputs, write scope, and evidence to return. Keep decisions and combined conclusions in the parent thread. Assign one owner to a shared production contract or overlapping files. Keep extraction tasks to observations and use a specialist to assess causality or normative meaning.

## Implementation plan handoffs

- **Investigate before drafting.** Give specialists the same active checkout revision, relevant local changes, and intended behavior. Delegate independent questions in parallel when their answers could change the plan. Ask the navigator for the production caller, effective configuration, owner, consumers, and reuse options. Bring in a standards or runtime specialist for disputed behavior. Ask the regression guard to identify existing coverage and propose the stimulus, production path, observations, and expected results before and after the change. Give verification any confirmed design decisions it depends on.
- **Draft with one owner.** The lead agent reconciles findings and owns the plan, including acceptance criteria, future commits, and verification. Ask specialists for source, clause, or artifact references and unresolved questions. Keep proposed test results distinct from executed evidence. Scope plan assignments to investigation, test design, and review.
- **Review a specific draft.** Give a fresh read-only reviewer the exact plan revision, original request, checkout and local changes, applicable plan checklist, and supporting evidence. Ask the reviewer to check the source-grounded design, acceptance criteria, commit dependencies, and test coverage, including reviewer documents for applicable protocol commits. Request actionable findings with plan locations and supporting evidence. Have the plan owner resolve material findings and return affected sections for recheck. Apply approval requirements from the checkout's planning route.

## Implementation and review handoffs

- Give the implementer the verified mechanism, effective configuration and owner, permitted edit surface, and verification claim from `inet-code-authoring`. Investigate separately when unresolved facts control the edit. A complete initial assignment can include write authority.
- Pass verification the stable diff and behavior claim. Include the exact configuration, run or seed, and loaded artifact when those determine the result. A runner or linkage failure leaves the claim untested. Evidence that changes the mechanism or owner requires a revised contract and reverification of affected claims.
- For a correctness review, give the reviewer the exact patch or range, the claim, and the verification record. Use `inet-code-review`. Use `inet-architectural-requirements` for the applicable source or formal compliance review. Route any correction back to the writer and recheck the finding before closing the review. Apply approval and sealing requirements from the project route.

When source, configuration, and traces disagree, reconcile the revision, effective model, library, and observation boundary. A trace proves what happened in its run. A complete source path can establish that a state transition is impossible in the supported path. For a normative claim, use the applicable standards clause. Establish intentional model divergence through documented behavior or an approved design decision. Architecture and naming exception ledgers cover their own domains.
