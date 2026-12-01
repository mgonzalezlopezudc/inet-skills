# Specialist platform bindings

Codex registers specialists in `.codex/agents/<name>.toml` and Antigravity uses `.antigravity/agents/<name>.toml`. Select the registered agent type when the runtime exposes it. Its configuration takes precedence over the class overview in [MODELS.md](../../../../MODELS.md). Skill-level `agents/*.yaml` describe skill activation.

If Antigravity exposes only tier choices, use `pro` for specialist reasoning and `flash` for bounded extraction. When using Kimi, use `explore` for read-only evidence and `coder` for execution or edits. If the runtime lacks a registered agent, give the available worker the role's evidence and write boundaries. Disclose a substitution when it limits the interpretation of the result.
