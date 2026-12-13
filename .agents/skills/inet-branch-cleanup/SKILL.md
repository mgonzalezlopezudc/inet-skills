---
name: inet-branch-cleanup
description: Reconstruct an opp_repl-tested INET series on a fixed base when it needs mixed-hunk splits, temporary scaffolding, semantic repairs, baseline corrections, repeated regrouping or detailed attempt records. Use inet-branch-cleanup-simple for a clear linear reconstruction. Exclude planning alone, audits and upstream rebases.
---

# INET branch cleanup

Reconstruct the series from a pinned `base` on a new branch, typically `cleanup/<name>`. Keep the original `topic` ref and SHA intact. Use [project guidance](../../references/project-guidance-discovery.md) for series, protection, baseline, and verification requirements, and [command execution](../../references/command-execution.md) for worktrees and `opp_repl` sandbox handling.

## Plan the split

Read the full `base..topic` diff and history. Assign each part of the diff to one change group by intent. Split below hunk level when adjacent edits serve different purposes. Map groups to output commits and their prerequisites. A group can supply several commits if its changes need to land at different points.

Use [inet-pull-request-authoring](../inet-pull-request-authoring/SKILL.md) for commit boundaries, order, and baseline placement. Record the pinned inputs, group-to-commit mapping, and [verification scope](references/opp-repl-contract.md) in the [execution log](references/state-log.md). Obtain approval for the groups and commit plan where the user has yet to authorize them.

## Reconstruct and verify

1. Apply each commit's assigned changes and inspect `git diff "$clean_head" "$topic_sha" --`. The coverage ledger tracks whether the residual diff contains exactly the outstanding changes. Diff size cannot establish coverage because line shifts and hunk joins change its output.
2. Prefer an order in which the commits stand alone. If a valid intermediate state needs a temporary shim or retained code, record its content, opening commit, and planned removal. Keep independently approved baseline corrections as explicit residual diffs.
3. Use the [incremental build recipe](../../references/incremental-builds.md) and the [cleanup comparison rules](references/opp-repl-contract.md) for every output commit. Record the tested SHA, selected cases, and result before treating it as a safe point. Apply any build exemption in the active series policy and document its basis.
4. Diagnose surprises against pinned `topic`, pinned `base`, and the preceding clean commit. If the repair changes the approved boundaries, order, or behavior, obtain approval for the revised plan. Before rewriting validated history, keep its tip under a separate ref such as `cleanup-checkpoint/<name>/20261201T120000Z`. The separate prefix avoids Git's branch-name collision and the timestamp omits colons.

## Deliver the series

Require an empty `git diff "$topic_sha" "$clean_sha" --` except for exact baseline differences approved through the current procedure. Close every temporary detour and account for every group. Run the final union of directly related `opp_repl` cases and verify any intermediate commit whose SHA changed after its check. Audit the finished series with [inet-pull-request-authoring](../inet-pull-request-authoring/SKILL.md). Publication follows the user's authorization.
