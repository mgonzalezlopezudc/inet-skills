# Rebase failure recovery and adaptation

Compare the failure against the applicable [controls](opp-repl-contract.md) to identify the first causal divergence. If plain upstream already fails, preserve that control and seek approval for a checkpoint subdivision, replacement, or skip supported by the evidence.

Keep a completed but failing replay on its attempt ref. For a replay interrupted by conflicts, record the last committed SHA, the input commit being applied and the remaining manifest. Before resolving or aborting, save `git status --porcelain=v2`, `git ls-files -u`, the conflicted files and the staged and unstaged binary diffs outside the replay worktree. A branch ref preserves only committed content. Preserve any proposed resolution separately, including new files, before discarding the attempt. Link these artifacts in the [attempt record](state-log.md#attempt-record). Resume from the recorded anchor on a fresh attempt and verify the reconstructed state before promotion.

Record semantic adaptations as fix commits. If mechanical conflict resolution must be folded into a replayed commit, record the adapted topic SHA. Apply [code authoring](../../inet-code-authoring/SKILL.md) and [architecture and seal requirements](../../inet-architectural-requirements/SKILL.md) for semantic source changes.

For each adaptation, record the fix SHA or folded resolution, affected topic commit, upstream interaction, restored contract, and the same check before and after the fix. Record accepted residual differences and applicable approvals. Obtain approval before promoting an adaptation outside already authorized scope.
