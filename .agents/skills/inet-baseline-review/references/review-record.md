# Persistent record for baseline review

Use the project report location when defined. Keep the report and retained artifacts outside temporary run output and accepted baseline paths.

## Review header

Record the pinned source history and baseline revisions, local changes, stage boundary and run budget, test scope and toolchain, and worktree and artifact paths. For reused builds, keep the last successful source tree, configuration, and build log.

## Baseline inventory fields

Follow the [baseline inventory](baseline-inventory.md). Record the selected files, exclusions and evidence, source origin and evidence per file, recovery budget and work consumed, and ancestry or missing history. Record tested controls and their outcomes separately from historical origins.

## History index

List each selected source commit with its SHA, original subject, author date, comparison parent, and observed scope. Link each commit to its attribution records. A shared record can cover an exact set of commits when smaller controls failed. Keep each commit in the index.

## Attribution record

Give each distinct cause a stable ID and record its underlying evidence.

- Source SHA or commit set, comparison parent, relevant paths or patch, and results of narrower controls.
- Tested configurations and runs, changed values or images, additions and removals, and unchanged controls. Define relative differences when used and distinguish missing values from zeros.
- Trigger, old and new actions, and the observed effect. Cite an independent basis for correctness and state evidence limits.
- Exact commands and exit statuses, source and build identities, result artifacts, and the evidence revision.
- Predicted and observed reverse-patch effects, restored forward control, and any valid old control.
- Predecessor baseline, candidate identity, and candidate dependencies.

## Candidate chains and decisions

Keep a chain per baseline repository. Each transition links its attribution record, predecessor, and immutable candidate. Record cancelling transitions and interacting changes. Preserve links when one source cause affects both chains.

Store human decisions on the attribution record as dated entries with the exact evidence revision, candidate, reason, and source. Derive index and chain summaries from these entries. Preserve rejected proposals and earlier decisions. If candidate, patch, evidence, scope, or correctness claim changes materially, record the invalidation and obtain a decision on the revised candidate. Editorial corrections preserve the decision.

## Final reconciliation

Map each altered baseline path to its accepted attribution record and the fresh comparison at the pinned final source SHA. Record untested cases, final and transient differences, approved scope, post-update tests, and verified publication status by repository. Record the source master revision before and after the review.
