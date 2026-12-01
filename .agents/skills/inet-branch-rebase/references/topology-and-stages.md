# Rebase topology and stage execution

## Integration mode

Choose exactly one mode:

- **`parallel-end`** — Advance each group independently across plain upstream checkpoints. Combine all groups only at pinned `main`.
- **`lockstep`** — Advance every group to one checkpoint. Assemble their combined state. Test that state before the next checkpoint.
- **`serial`** — Finish one group across every checkpoint. Advance the next group across the same checkpoints. At each checkpoint, use the previous group's tested state at that checkpoint as the base.

Use independent traversal for groups with independent behavior. Use lockstep when combined behavior needs verification at each checkpoint. Use serial when groups require tested effects from earlier groups on the same checkpoint.

## Anchors and replay manifests

For every group/stage, record separately:

- **stage anchor** — supplies current upstream and earlier-group context but contains none of the current group's replay manifest;
- **replay manifest** — ordered original topic commits plus each approved adaptation assigned to the group.

Create each attempt from the anchor and apply every manifest item exactly once. Use the previous same-group safe point as a comparison.

Use plain upstream checkpoint `Sj` as the anchor for `parallel-end`, individual `lockstep` attempts, and serial group 1. For serial `Gi` where `i > 1`, use `G(i-1)`'s promoted safe point at `Sj`. Complete all checkpoints for the predecessor before starting the next serial group.

`stage-0` is the first tested replay. Its anchor is `base` except for later serial groups, where the predecessor's promoted `stage-0` point is the anchor.

## Attempts and safe points

For each group/checkpoint:

1. Start `rebase/group-<id>/attempt/<stage>-<attempt>` at the resolved anchor and apply the manifest once in recorded order.
2. Prove the checkpoint is an ancestor, the current group is absent from the anchor, and the linear segment maps one-to-one from source manifest SHAs to result SHAs. Record the tree comparison.
3. Run the [scoped checks](opp-repl-contract.md), preserve the result, and keep the recorded attempt ref immutable regardless of outcome.
4. Promote a passing SHA to `rebase/group-<id>/stage-<stage>`.

The `attempt/` and `stage-` namespaces are separate because a Git ref cannot be both a leaf and a directory. Branches, not tags, are authoritative.

For lockstep, assemble `rebase/integration/attempt/<stage>-<attempt>` from plain `Sj`, replay all current manifests once in approved order, and test the union scope. Promote only a passing combined SHA to `rebase/integration/stage-<stage>`; no group advances before it exists. For parallel-end, do the same at `main` using `final` names. In serial mode, the last group's tested safe point is the combined accumulated state.

Use [failure recovery](failure-recovery.md) for a failed attempt or upstream control.
