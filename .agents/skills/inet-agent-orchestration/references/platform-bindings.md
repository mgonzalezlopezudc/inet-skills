# Specialist platform bindings

Codex registers specialists in `.codex/agents/<name>.toml` (with project limits in `.codex/config.toml` and skill activation metadata in `agents/openai.yaml`). Antigravity discovers custom subagents in `.agents/agents/<name>.md` and skills directly from `SKILL.md` frontmatter. Prefer the registered agent type; its active configuration takes precedence over `MODELS.md`.

Skills-only deployments omit the model catalog and specialist bindings. For ordinary work use the available project procedures directly. Check that the runtime exposes the role and its required skills. If a required setting is unavailable, report it and leave the affected assignment pending unless a substitute is authorized.

## Codex

- For a fixed specialist, pass its registered `agent_type` without model or effort overrides. Default to `fork_turns="none"` to preserve the role's settings. Require it for independent reviews and fresh contexts. Supply a self-contained assignment with the revision, evidence, relevant skills and write boundaries. Use a full-history fork only when sharing the history and inheriting the parent model and effort are both acceptable. It rejects explicit overrides.
- When a different setting is authorized, check the runner's model list and use a configurable `worker` with `fork_turns="none"`, `model` and `reasoning_effort`. Carry over the specialist instructions and verify that the worker can meet the required access limits.
- The `inet-reviewer` role uses `workspace-write` for build, test and diagnostic artifacts. Its instructions protect source files and other review inputs. If filesystem enforcement is required, use a role with `sandbox_mode = "read-only"` and the necessary review skills.

After supplying missing evidence, escalate only the unresolved question within the authorized budget. For implementation questions Terra cannot settle, try GPT-6.2 Sol High. For complex regressions Sol cannot resolve, try GPT-6.3 Astra Medium. For consequential ambiguity remaining at Astra Medium, try High. Consider XHigh if a consequential question remains unresolved after High, including conflicting standards, simulation causality or architectural constraints.

## Antigravity

Antigravity subagents (`invoke_subagent` and `.agents/agents/<name>.md`) expose model tiers (`inherit`, `flash_lite`, `flash`, `pro`) without per-subagent effort overrides, and allow passing a tier override at invocation time (for example `flash_lite` for trivial extraction). The tier declared in `.agents/agents/<name>.md` and listed in `MODELS.md` is the authorized Antigravity subagent binding. When running through Antigravity CLI (`agy`) or `/swarm` with explicit model selection, use the Gemini 4 model and effort in `MODELS.md`, escalating to `gemini-4-neon / xhigh` or `gemini-4-carbon` only for unresolved review, diagnosis, or standards conflicts.

Antigravity `commandExecutionPolicy: sandbox` permits workspace writes through `run_command`. Read-only and non-patching Antigravity subagents omit `edit_file` and `write_file` from `tools` and rely on instructions to prevent shell writes.
