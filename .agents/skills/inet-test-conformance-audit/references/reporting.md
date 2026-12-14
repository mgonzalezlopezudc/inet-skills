# Verdicts and report records

Assign one primary verdict per behavior claim and scenario group. Split a group if a different fixture, observation, or rule changes the verdict. Group repetitive assertions that have the same verdict for the same reason.

| Verdict | Use when |
| --- | --- |
| Correct | The assertion checks the stated specific rule in the established scenario. A narrow check of modeled frame fields or a serializer's output may be sufficient at that boundary. |
| Wrong expectation | The expected result conflicts with the rule or rules out a standards-permitted alternative as part of a conformance claim. An implementation policy can select one allowed alternative and have its own regression. |
| Invalid fixture | The scenario depends on a condition or stimulus that invalidates the conformance claim. A purposely malformed input is valid for checking an explicitly specified malformed-input rule. |
| Insufficient observation | The trigger or claimed result may be absent or wrong while the assertion still passes. Give a concrete false-pass case. |
| Outside standard scope | The check concerns a model contract, exact simulator trace equality, empirical baseline, or an optional feature without a mandatory behavior established here. An unconditional placeholder has no executable conformance check. |
| Unresolved | The evidence cannot establish the controlling clause, its applicability, or what the observation represents. State the missing fact. |

Use a pinned source locator and a specific edition, normative clause, table or equation, and page or stable section anchor. Test descriptions and comments can help find the intended requirement, but executable checks determine what is covered. For a test with no applicable mandate, identify the actual oracle and its source. State a runtime outcome only if observed, with its run identity and any setup changes.

For **Outside standard scope**, add the [regression assessment](regression-review.md) as a `regression_review` object on the assertion group:

```json
{
  "contract": "Under the configured workload, eligible sinks should receive comparable throughput.",
  "correctness": "Incorrect",
  "usefulness": "Limited",
  "regression": "A throughput imbalance between sinks escapes this check.",
  "basis": "Static inspection shows there is one sink. Its deviation from the mean is always zero."
}
```

The renderer lists these assessments separately from standard verdict totals. Older records without the object appear as **Not assessed**. For new audits, verify that every outside-scope group received an assessment, including any unresolved or tracking-only cases.

## Files for the renderer

Create a separate audit directory for the pinned selection. Put this in `audit.json`, with the full verified Git commit and the exact list of repository-relative test files:

```json
{
  "revision": "0123456789abcdef0123456789abcdef01234567",
  "scope": "IEEE 802.11 protocol tests in the selected directory",
  "tests": ["tests/protocol/wifi/Example.test"]
}
```

If the user requires particular reviewer settings, add `"reviewer_requirements": {"model": "gpt-6.2-sol", "effort": "high", "speed": "standard", "fresh_context": true}` to `audit.json`, keeping only required fields. Omit the object for unconstrained reviews. A pilot preference alone does not constrain the audit.

To check compatibility offline, optionally capture the runner's model IDs and supported efforts in `audit.json` before dispatch. The format is `"model_efforts": {"model-id": ["low", "medium", "high"]}`. Include every model and effort available for the audit, including escalation options. Preserve the snapshot on resume. With a snapshot, `--strict` requires a supported model and effort on every record and checks that the requested settings have a match. Without one, the renderer checks declared requirements and leaves compatibility unverified. Historical reports never depend on today's runner catalog.

For constrained reviews or a snapshot, replace the example reviewer label below with an object such as `"reviewer": {"model": "gpt-6.2-sol", "effort": "high", "speed": "standard", "fresh_context": true, "context_id": "agent-42"}`. Record observed settings from the runner. Omit unavailable fields or use `"speed": "unverified"` when speed cannot be confirmed. A fresh context requires both a confirmed fresh start and a distinct runner context or agent ID per file. The renderer compares recorded values and cannot independently verify a spawn. It lists mismatches in the report and fails `--strict` for missing or incompatible evidence. A plain label remains valid for unconstrained audits without a snapshot.

Save exactly one complete record per reviewed file. The path is derived by adding `records/` before the full test path and `.json` after it, for example `records/tests/protocol/wifi/Example.test.json`. Include all substantive assertions and material scenario variants, or state the narrower reviewed scope explicitly in the inventory. Use the actual reviewer model and effort when available.

```json
{
  "test": "tests/protocol/wifi/Example.test",
  "revision": "0123456789abcdef0123456789abcdef01234567",
  "reviewer": "gpt-6.1-terra / medium",
  "checks": [
    {
      "source": "Example.test:24–42; test.ini:5–19",
      "assertion": "Requires any DATA and any ACK at the transmitting MAC",
      "fixture": "Individually addressed data configured for Normal Ack",
      "requirement": "The intended recipient acknowledges the qualifying MPDU after SIFS",
      "evidence": "IEEE 802.11-2024 §10.3.2.11, PDF p. 1906",
      "verdict": "Insufficient observation",
      "reason": "An unrelated ACK can match. The check never pairs the ACK and the data or measures SIFS."
    }
  ]
}
```

Set `skill_dir` and `audit_dir` to the skill and audit directories. Run `python3 "$skill_dir/scripts/render_audit.py" "$audit_dir"` to refresh `report.md` and `verdicts.svg`. For a new audit, finish with `--strict` to require every file record and every outside-scope assessment. Use `--require-complete` for a file inventory check on legacy records. The chart counts assertion groups. Per-verdict file counts can overlap when a file contains several verdicts.
