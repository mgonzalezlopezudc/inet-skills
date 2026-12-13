# Specialist platform bindings

Codex registers specialists in `.codex/agents/<name>.toml` and Antigravity uses `.antigravity/agents/<name>.toml`. Prefer the registered agent type. Its active configuration takes precedence over [MODELS.md](../../../../MODELS.md). Skill-level `agents/*.yaml` describe skill activation.

Check the active runner before dispatch. A fixed role cannot accept a model or effort override. For an explicit requirement or justified escalation, use a configurable worker with the same role instructions and access limits only if the runtime permits it. If a required setting is unavailable, report the limitation before substituting. For optional escalation, retain the registered role and report any remaining uncertainty.

If Antigravity exposes only tier choices, use `pro` for specialist reasoning and `flash` for bounded extraction. When using Kimi, use `explore` for read-only evidence and `coder` for execution or edits. If the runtime lacks a registered agent, give the available worker the role's evidence and write boundaries. Disclose a substitution when it limits the interpretation of the result.
