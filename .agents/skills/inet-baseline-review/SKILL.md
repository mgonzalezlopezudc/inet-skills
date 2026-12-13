---
name: inet-baseline-review
description: Inventory statistical and chart baselines for a selected INET area. Review source history from the oldest selected baseline in bounded stages. Attribute changes to their smallest justified causes. Use for baseline provenance, attribution, and publication preparation. Do not use for test execution alone or fingerprint refreshes.
---

# Review statistical and chart baselines

Use the active checkout's baseline, diagnosis, and gate procedures. Use [inet-statistical-tests](../inet-statistical-tests/SKILL.md) for scalar comparisons and [inet-chart-tests](../inet-chart-tests/SKILL.md) for image comparisons in scope. See [project guidance discovery](../../references/project-guidance-discovery.md) and [command execution](../../references/command-execution.md).

## Establish the baseline history

1. Pin the source endpoint and baseline repository revisions. Inventory the selected files by latest baseline commit and publish the grouped tables before selecting the source range or running simulations. See [baseline inventory](references/baseline-inventory.md).
2. Search for historical source origins within a finite lookup or time budget. At the limit or when the evidence runs out, report unknown origins and their effect on the review. A passing control establishes reproducibility under its tested conditions. Historical origin needs its own evidence.
3. Start at the oldest selected source origin by Git ancestry. Introduce each baseline at its own source origin. If the oldest source origin is unknown or the source branches are incomparable, record the gap and get agreement on any alternative start. Honor an explicit source range and report excluded history.
4. List the selected source commits with original subjects, author dates, and comparison parents. Identify merge parents and history omitted by first-parent traversal. Before control builds or simulations, use an agreed stage boundary, selected cases, and time or run limit that includes build cost. An existing authorization can supply that boundary.

## Run matched controls

Use task-owned worktrees and compatible [incremental builds](../../references/incremental-builds.md). Preserve source master and original baseline revisions. Check where each runner reads references and writes diagnostics because separate source worktrees can share a baseline target. Keep candidate files isolated from accepted baseline paths.

At each baseline's source origin, run a scoped comparison with that baseline. Record any mismatch as an unresolved control item. Match configuration, run, seed, duration, mode, and relevant tools across controls and preserve exact commands, source identities, exit statuses, and artifacts. If an old revision needs compatibility changes, record those separately and verify their effect before relying on that control.

## Attribute the changes

Start with each relevant commit and its comparison parent. Narrow to a hunk when useful. If a revision cannot run, use the smallest executable set of commits and record the failed smaller controls. Keep intermediate comparisons when changes can cancel. A final match can hide two opposing changes.

Identify each scalar by configuration, run, module, result name, and unit. Record old and new values and their absolute differences, with relative differences where defined. For chart changes, retain the old, new, and difference images and identify which input results or export settings caused the movement. Account for additions, removals, and renames.

For each distinct change, explain the trigger, responsible component, old and new actions, and observed result effect. Cite an independent correctness basis such as a requirement, analytical result, or protocol trace. Separate model changes from scenario, instrumentation, chart script, and export environment changes. Record interactions or unexplained differences at the scope actually tested. See [review record](references/review-record.md).

### Reverse control

When a forward comparison leaves the cause unclear, use an isolated patch on the new revision to restore the suspected old action. Save the patch and base SHA. State the expected effect before execution. Compare the new, reverse-patched, and restored new trees under matching conditions, rebuilding incrementally after each compiled change. Include the old control when available.

Check the predicted mechanism and result. Other accepted changes can prevent a complete match to the old trajectory. If the old source cannot run, use independent evidence for the restored defect and label the unverified historical differences.

## Track decisions and reconcile

Keep a review index and candidate chain for each baseline repository. Store human decisions on individual attribution records against exact candidate and evidence revisions. Record mixed decisions separately when one commit moves several results. Material changes invalidate the affected decision. Editorial changes preserve it. Keep dependent candidates provisional while an upstream decision is pending or rejected.

Continue within the agreed stage while decisions are pending. At a checkpoint, report examined commits, explained differences, accepted differences, unresolved items, and the next bounded action. Mark untested cases and distinguish them from cases unchanged within the tested scope. Link commands and detailed inventories from the review index.

Before publication, compare the accepted candidate chain with fresh scoped results at the pinned final source SHA. Account for every changed path, including removals and intermediate changes that cancel. Leave unresolved or rejected changes outside the accepted chain. Follow the active checkout's procedure for attribution, approvals, and required source pin trailers when the publication includes a source series. For a baseline-only publication request, preserve source history and report any required pin work outside that scope.

Follow the [baseline procedure](../../references/command-execution.md#compare-and-update-baselines) for replacement and verification. Record the verified remote revision and outcome for each authorized publication.
