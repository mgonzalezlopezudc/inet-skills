# Rebase execution log

Keep a resumable execution log in `ai-logs/executions/`. Link separate initial analysis when the comparison is lengthy.

## Plan and current state

Record the pinned inputs, target branch, approved commit groups and checkpoints, integration mode, and test controls. Record each group's latest tested safe point and next action. When approval changes a group or the checkpoints, keep the old plan and its attempts traceable to the revised plan.

## Attempt record

Append an entry for each individual or combined attempt, including failures. Record the branch and SHA, stage anchor, ordered manifest with its source-to-result SHA mapping, controls, selected verification and evidence, and promotion or next action. Distinguish the group's first tested replay at `stage-0` from its anchor. For a repair, add the [adaptation evidence](failure-recovery.md).

## Final result

Record the target SHA, approved commit coverage and order, immutable attempt and safe-point refs, per-commit and final-union results, and attribution of material differences. Map each adaptation to its topic and upstream causes and its final destination. Link the final series audit and any publication evidence.
