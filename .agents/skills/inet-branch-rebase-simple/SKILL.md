---
name: inet-branch-rebase-simple
description: Rebase a tested, linear INET topic once onto one pinned upstream target. Each commit must replay once without conflicts, overlapping contract changes, semantic adaptations, commit restructuring, or new baseline changes. Use ordinary Git when no INET evidence is required. Use inet-branch-rebase for staged work or a detailed record of attempts.
---

# INET simple branch rebase

Use [project guidance](../../references/project-guidance-discovery.md) for series and verification policy, and [command execution](../../references/command-execution.md) for worktrees and `opp_repl` sandbox handling.

## Establish the controls

Pin a linear `topic` with passing evidence for the directly related `opp_repl` cases, and pin the upstream `main`. Verify that `base` is an ancestor of both. Keep all input refs intact. Compare `base..topic` and `base..main` and trace dependencies to rule out overlap in changed contracts, including coupling through unchanged callers.

Record the one-to-one replay plan, [scoped test selectors](../inet-opp-repl/SKILL.md), build mode, and final union. Obtain approval if the user has yet to authorize that replay. Run the directly related cases that exist on pinned `main` as the upstream control, or use equivalent evidence for that SHA. Identify the cases introduced by the topic.

## Replay and verify

In the reconstruction worktree, check out a new branch at pinned `topic`. Replay exactly the commits after pinned `base`:

```sh
git rebase --no-update-refs --empty=stop --onto "$main" "$base"
```

The explicit override protects the input branches even with `rebase.updateRefs=true`. Verify that the input refs still resolve to their recorded SHAs. Investigate any conflict or newly empty commit before continuing. Check that `main` is an ancestor of the result, the resulting topic range has no merges, and

```sh
git range-diff "$base..$topic" "$main..$target"
```

shows an equal pair at the same ordinal for every commit. A successful `range-diff` exit status only means it produced the comparison.

Walk the rebased commits oldest to newest in one [incremental build workspace](../../references/incremental-builds.md). Apply the active per-commit requirements and record both SHAs, scoped build/test outcome, and evidence path. Attribute the result to the topic, the upstream control, or their combination. Run the union of directly related cases at `target` and audit the series with [inet-pull-request-authoring](../inet-pull-request-authoring/SKILL.md).

Route to `inet-branch-rebase` for uncertain dependency overlap, a failing control, replay differences or conflicts, unexplained verification results, semantic adaptations, or baseline changes. Carry forward the pinned refs, controls, and evidence.
