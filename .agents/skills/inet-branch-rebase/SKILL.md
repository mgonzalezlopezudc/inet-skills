---
name: inet-branch-rebase
description: Rebase an opp_repl-tested INET topic branch across approved upstream checkpoints. Preserve each attempt and its evidence of regression checks. Use for high-risk rebases onto changed upstream history. Do not use for ordinary one-shot rebases or history cleanup on a fixed base.
---

# INET branch rebase

Use [project guidance](../../references/project-guidance-discovery.md) for series, protection, baselines, and verification. Use [command execution](../../references/command-execution.md) for worktrees and `opp_repl` sandbox handling.

## Plan the stages

Pin the original `topic` and upstream `main`, verify that the pinned `base` is an ancestor of both, and name a new target branch. Keep these inputs fixed for the campaign. Compare both `base..topic` and `base..main` to identify changed contracts, dependencies, and regression scope.

With [inet-pull-request-authoring](../inet-pull-request-authoring/SKILL.md), group whole input commits in replay order and account for each exactly once. Select upstream checkpoints and an integration mode using [topology and stages](references/topology-and-stages.md). Record the plan and [selected controls](references/opp-repl-contract.md) in the [execution log](references/state-log.md). Obtain approval for unapproved groups, order, topology, or drops. Splits and squashes need separate scope.

## Replay and verify

Use the [stage instructions](references/topology-and-stages.md) to keep replay sources distinct from stage anchors. Preserve each attempt on its own ref and reuse compatible [build workspaces](../../references/incremental-builds.md). Promote a stage when the required cases run and its result is attributable to upstream or to the approved topic effect. Follow [failure recovery](references/failure-recovery.md) if a stage requires repair, or when the upstream control invalidates a checkpoint. Continue within approved checkpoints and scope without a new approval for each passing stage.

When every group reaches pinned `main`, [assemble and verify the target](references/finalization.md) with the accepted adaptations and without scaffolding used only during replay. Follow the active project procedure for any baseline change or publication the user authorized.
