# Specialist defaults

<!-- Generated from .agents/skill-suite.yaml by --write-metadata -->
These defaults apply to specialists. The parent model is selected independently.

Packages include a specialist when orchestration and its required skills are present. See [platform bindings](.agents/skills/inet-agent-orchestration/references/platform-bindings.md) for runner selection, Antigravity tier mapping, and escalation.

| Specialist | Codex | Antigravity (model / effort, subagent tier) |
| --- | --- | --- |
| inet-evidence-miner | gpt-6.1-terra / low | gemini-4-hydrogen / low (flash) |
| inet-implementer | gpt-6.1-terra / high | gemini-4-hydrogen / high (flash) |
| inet-navigator | gpt-6.1-terra / medium | gemini-4-hydrogen / medium (flash) |
| inet-regression-guard | gpt-6.2-sol / medium | gemini-4-hydrogen / medium (flash) |
| inet-results-analyst | gpt-6.2-sol / medium | gemini-4-hydrogen / medium (flash) |
| inet-reviewer | gpt-6.3-astra / medium | gemini-4-neon / high (pro) |
| inet-simulation-detective | gpt-6.3-astra / medium | gemini-4-neon / high (pro) |
| inet-wifi-specialist | gpt-6.3-astra / medium | gemini-4-neon / high (pro) |
