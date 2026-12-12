---
name: inet-80211-walkthrough-writer
description: Create, revise, or review INET IEEE 802.11 walkthroughs from current configuration and generated evidence. The active checkout must provide the shared analyzer and its README. Use for feature explanations with scalar/vector plots, PCAP statistics, tables, and frame exchanges. Do not invent or restore an absent analyzer workflow.
---

# Write IEEE 802.11 walkthroughs

Follow the active checkout's repository-layout, documentation, and evidence routes. [Project guidance discovery](../../references/project-guidance-discovery.md)

## Capability and placement

Apply the project layout rules to the requested document and check that `examples/ieee80211/analysis/wifi_analysis.py` and its `README.md` are tracked in the active checkout. Report an unsupported workflow if either file is missing or the placement conflicts with those rules. The analyzer must come from the active checkout.

## Analysis boundary

The shared analyzer owns all published scalar/vector and PCAP plots and tables, including frame-exchange timelines. Extend the analyzer when an evidence view is missing. Preserve generated marker blocks and ledger entries. Use other diagnostic tools to investigate unresolved questions outside the walkthrough's generated content.

## Workflow

Use the walkthrough contract for authored sections, evidence statuses, and the ledger. Start a new walkthrough from the template. [Contract](references/walkthrough-contract.md) [Template](assets/walkthrough-template.md)

Inspect the scenario and retained sessions. For new evidence, run and report under one session ID, and publish its generated blocks when editing the walkthrough. [Analyzer commands](references/analysis-machinery.md)

Set `skill_dir` to this skill's directory and `walkthrough` to the document path.

```sh
python3 "$skill_dir/scripts/validate_walkthrough.py" \
  --require-analysis-visuals "$walkthrough"
```
