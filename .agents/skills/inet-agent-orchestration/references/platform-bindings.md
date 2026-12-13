# Specialist platform bindings

Codex registers specialists in `.codex/agents/<name>.toml` and Antigravity uses `.antigravity/agents/<name>.toml`. Prefer the registered agent type. Its active configuration takes precedence over [MODELS.md](../../../../MODELS.md). Skill-level `agents/*.yaml` describe skill activation.

Check that the runtime exposes the role and its required skills. If a capability is missing, use a supported local path or report the gap. Fixed roles cannot accept overrides. For a different model or effort such as `xhigh`, use a configurable worker when permitted and preserve the required instructions, independence and access limits. If a required setting is unavailable, report it and leave the affected assignment pending unless a substitute is authorized.

Codex can use GPT-6.3 Astra as an alternative to Sol for review, diagnosis or standards work.

If Antigravity exposes only tiers, use `pro` for specialist reasoning and `flash` for bounded extraction. For Kimi, use `explore` for read-only evidence and `coder` for execution or edits.
