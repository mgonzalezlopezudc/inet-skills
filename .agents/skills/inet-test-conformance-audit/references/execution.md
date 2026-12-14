# Independent reviews and usage

Follow the [orchestration cost controls](../../inet-agent-orchestration/SKILL.md#control-cost) for batch sizing, usage limits and retries. Pin user-required [reviewer settings](reporting.md#files-for-the-renderer) before dispatch. On resume, check existing records against the revision and current requirements. Reuse matching reviews and reassign only missing or incompatible ones. For one fresh context per test, give each reviewer the pinned revision, exact test path, source edition or locator, and record contract. Share clause indexes and harness entry points. Withhold earlier verdicts. Record any unmet model, effort, or context requirement.

Preserve each explicit model, effort, speed, context and budget constraint throughout the pilot, escalation and retries. Fill only unspecified settings. Before dispatch, verify the chosen model and effort together against the active runner, including fixed roles. If a required setting cannot be verified or satisfied, report it and leave the affected work pending unless a substitute is authorized.

For cost-sensitive pilots, prefer **GPT-6.1 Terra, medium effort** on Codex or **Gemini 4 Hydrogen, medium effort** (`flash` subagent tier) on Antigravity when compatible. For example, an effort-only requirement of High permits Terra High. Prefer Standard speed on Codex when selectable. Verify speed separately through runner controls or telemetry. Report it as unverified when unavailable.

Cover a simple field check, an exchange, and a fixture or edition ambiguity. Verify the clauses, fixture deductions, and verdicts before scaling. For multistep timing or role rules and consequential disagreements, consider the default `inet-reviewer` configuration in [MODELS.md](../../../../MODELS.md) or **GPT-6.2 Sol, medium** on Codex when constrained. Apply the same compatibility checks before switching.

Follow the [platform bindings](../../inet-agent-orchestration/references/platform-bindings.md) for dispatch. On Codex, spawn each independent reviewer with `fork_turns="none"`. For the Terra pilot or another authorized setting that differs from the fixed reviewer, give a configurable worker the explicit model, effort, audit instructions and read-only scope. Record the actual model and effort (or subagent tier when the runner exposes tiers only).

Codex usage: [Pricing](https://learn.chatgpt.com/docs/pricing) · [Usage dashboard](https://chatgpt.com/codex/settings/usage)
