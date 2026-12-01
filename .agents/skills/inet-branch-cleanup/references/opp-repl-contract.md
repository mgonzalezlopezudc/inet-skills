# Cleanup-specific opp_repl contract

Use [inet-opp-repl](../../inet-opp-repl/SKILL.md) for command discovery, dependency mapping, common result semantics, baseline-update boundaries, and the structured verification envelope. This reference adds the cleanup comparison and commit-type oracle.

## Scope and controls

Map the commit's assigned changes to directly related cases. Use a focused run-0 fingerprint as a smoke check when useful. Select statistical, chart, seed, or parameter coverage according to the active test procedure and the behavior under review.

Use these controls for a surprising result:

- `topic` — the pinned intended final behavior;
- `base` — the pinned starting behavior;
- `clean@prev` — the previous promoted clean safe point, isolating the current commit.

## Commit-type oracle

- **Refactor / chore / docs** — the selected behavior signal remains identical to the previous safe point. A mismatch means the commit is misclassified or defective. Stop and investigate; do not re-record a baseline to preserve the label.
- **Fix / feature** — the signal may change only in predicted configurations and for the explained behavior claim. Unrelated selected configurations remain identical.

Record the scoped build and test results for each output commit. A zero-case selection cannot promote a safe point.
