---
name: inet-branch-cleanup-simple
description: Rebuild a tested, linear INET topic branch on the same pinned base. Use when the squash, reorder, reword, or small split is clear. The task must need no new baseline change, semantic repair, temporary detour, or repeated group revision. Use inet-branch-cleanup for complex reconstruction or a detailed record of attempts.
---

# INET simple branch cleanup

Use [project guidance](../../references/project-guidance-discovery.md) for series and verification policy, and [command execution](../../references/command-execution.md) for worktrees and `opp_repl` sandbox handling.

## Plan the reconstruction

Pin a linear `topic` with passing evidence for the directly related `opp_repl` cases and the existing `base`. Keep both refs intact. Use [inet-pull-request-authoring](../inet-pull-request-authoring/SKILL.md) and the full `base..topic` diff to map the existing commits or hunks to a clear output order. Include the build mode, expected behavior effect, and [scoped test selectors](../inet-opp-repl/SKILL.md). Obtain one approval unless the user already authorized those boundaries and order.

Verify the pinned input with `git merge-base --is-ancestor "$base" "$topic_sha"`. Keep existing baseline values with their approved behavior commits. Route unexplained verification results or a changed reconstruction plan to `inet-branch-cleanup`.

## Construct and verify

Construct the full series on a new branch from the pinned base. Require `git merge-base --is-ancestor "$base" "$clean_sha"` to succeed. Check that `git rev-list --merges "$base..$clean_sha"` is empty and `git diff --exit-code "$topic_sha" "$clean_sha" --` succeeds, including baseline files.

Walk the output commits oldest to newest in one [incremental build workspace](../../references/incremental-builds.md). Apply the active per-commit requirements and record each SHA, scoped build/test outcome, and evidence path. A zero-case selection provides no evidence. Behavior-preserving commits retain the selected signal. Attribute movement on fix or feature commits to the approved behavior. Run the final union of directly related cases and audit the finished series. Reuse verification of unchanged SHAs.
