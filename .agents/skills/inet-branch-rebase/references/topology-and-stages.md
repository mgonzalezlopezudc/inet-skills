# Rebase topology and stage execution

## Integration mode

Choose one mode for the pinned checkpoints from `S0 = base` through `main`.

- **`parallel-end`** — Advance independent groups separately and combine them only at pinned `main`.
- **`lockstep`** — When interactions need checking at every checkpoint, test the combined state before advancing any group.
- **`serial`** — When later groups require earlier ones, finish each group across all checkpoints before starting the next.

## Anchors and replay manifests

For every group/stage, record separately:

- **stage anchor** — supplies current upstream and earlier-group context but contains none of the current group's replay manifest;
- **replay manifest** — ordered original topic commits plus each approved adaptation assigned to the group.

Use plain upstream checkpoint `Sj` as the anchor for `parallel-end`, individual `lockstep` attempts, and serial group 1. For serial `Gi` where `i > 1`, use `G(i-1)`'s promoted safe point at `Sj`. The first tested replay at `S0` produces `stage-0` when it passes.

## Attempts and safe points

Reserve an unused branch prefix such as `rebase/<campaign>/` and record it in the execution log. All branch names below are relative to that prefix. Reuse it only to resume the same campaign. Keep previous attempt and safe-point branches intact.

For each group and checkpoint:

1. Start `group-<id>/attempt/<stage>-<attempt>` at the resolved anchor and apply the manifest once in recorded order.
2. Prove the checkpoint is an ancestor, the current group is absent from the anchor, and the linear segment maps one-to-one from source manifest SHAs to result SHAs. Record the tree comparison.
3. Run the [scoped checks](opp-repl-contract.md), preserve the result, and keep the recorded attempt ref immutable regardless of outcome.
4. Promote a passing SHA to `group-<id>/stage-<stage>`.

For lockstep, assemble `integration/attempt/<stage>-<attempt>` from plain `Sj`, replay all current manifests once in approved order, and test the union scope. Promote a passing combined SHA to `integration/stage-<stage>` before advancing. For parallel-end, do the same at `main` using `final` as the stage name. In serial mode, the last group's tested safe point is the combined accumulated state.

Use [failure recovery](failure-recovery.md) for a failed attempt or upstream control.
