# Specialist defaults

<!-- Generated from .agents/skill-suite.yaml by --write-metadata -->
The parent model is selected independently. Resolve each Codex family against the live model list through `agent-orchestration`. Generated TOML files use concrete defaults from the offline inventory. Honor explicit version requirements.

Profiles that enable specialists include each role whose required skills are present. Check the active runner for available roles and supported settings.

For authorized escalation, prefer Sol High for unresolved Terra implementation questions, then Astra Medium for complex regressions. Reserve Astra High and then XHigh for remaining consequential ambiguity. For explicit Antigravity model selection, reserve gemini-4-neon at xhigh or gemini-4-carbon for unresolved review, diagnosis or standards conflicts.

| Specialist | Codex | Antigravity (model / effort, subagent tier) |
| --- | --- | --- |
| inet-evidence-miner | terra / low | gemini-4-hydrogen / low (flash) |
| inet-implementer | terra / high | gemini-4-hydrogen / high (flash) |
| inet-navigator | terra / medium | gemini-4-hydrogen / medium (flash) |
| inet-regression-guard | sol / medium | gemini-4-hydrogen / medium (flash) |
| inet-results-analyst | sol / medium | gemini-4-hydrogen / medium (flash) |
| inet-reviewer | astra / medium | gemini-4-neon / high (pro) |
| inet-simulation-detective | astra / medium | gemini-4-neon / high (pro) |
| inet-wifi-specialist | astra / medium | gemini-4-neon / high (pro) |
