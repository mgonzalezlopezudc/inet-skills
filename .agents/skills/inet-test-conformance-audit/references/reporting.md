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

Example: a test that requires any DATA and ACK events can pass with an ACK for another exchange. Classify its immediate-ACK check as insufficient observation and name the missing data/recipient identity and timing relation. A serializer that checks independent expected bytes for the ACK receiver address can correctly check that field at the serialization boundary. The two judgments concern different observations.

## Files for the renderer

Create a separate audit directory for the pinned selection. Put this in `audit.json`, with the full verified Git commit and the exact list of repository-relative test files:

```json
{
  "revision": "0123456789abcdef0123456789abcdef01234567",
  "scope": "IEEE 802.11 protocol tests in the selected directory",
  "tests": ["tests/protocol/wifi/Example.test"]
}
```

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

Run `python3 <skill-directory>/scripts/render_audit.py <audit-directory>` to refresh `report.md` and `verdicts.svg`. Publish a partial snapshot early and refresh as verified records arrive. Use `--require-complete` for the final inventory check. The chart counts assertion groups. The separate file count for each verdict can overlap because a file can contain multiple verdicts. For a mutually exclusive file summary, define the rollup explicitly and keep the assertion verdicts available.
