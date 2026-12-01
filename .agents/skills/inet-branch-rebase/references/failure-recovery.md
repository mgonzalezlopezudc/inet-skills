# Rebase failure recovery and adaptation

Compare the failure against the applicable [controls](opp-repl-contract.md) to identify the first causal divergence. If plain upstream already fails, preserve that control and seek approval for a checkpoint subdivision, replacement, or skip supported by the evidence.

Keep the failed attempt and make repairs on a fresh attempt branch. Record semantic adaptations as fix commits. If mechanical conflict resolution must be folded into a replayed commit, record the adapted topic SHA. Apply [code authoring](../../inet-code-authoring/SKILL.md) and [architecture and seal requirements](../../inet-architectural-requirements/SKILL.md) for semantic source changes.

For each adaptation, record the fix SHA or folded resolution, affected topic commit, upstream interaction, restored contract, and the same check before and after the fix. Record accepted residual differences and applicable approvals. Obtain approval before promoting an adaptation outside already authorized scope.
