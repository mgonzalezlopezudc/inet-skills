# Rebase target assembly and finalization

1. Assemble the target on pinned `main` with the approved topic effects and accepted adaptations. Omit scaffolding used only during replay. Keep independent prerequisite adaptations before their first consumer. Fold other adaptations into the responsible rebased commit when authorized and retain the attempt that established the fix.
2. Verify approved topic coverage and order, and check that recorded attempt and safe-point refs still resolve to their recorded SHAs.
3. Run each final commit's applicable checks and the [final union](opp-repl-contract.md). Reuse evidence for identical SHAs and test scope. Use pinned topic and plain upstream controls to attribute material differences.
4. Audit the finished series with [inet-pull-request-authoring](../../inet-pull-request-authoring/SKILL.md) and complete the [execution log](state-log.md). Run applicable publication gates when publication is authorized.
