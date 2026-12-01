---
name: inet-architectural-requirements
description: Apply INET architecture, naming, and source-protection requirements to changes or audits under src/inet. Use for design, review, enforcement, and sealing decisions.
---

# INET architectural requirements

Follow [project-guidance-discovery.md](../../references/project-guidance-discovery.md) to the active checkout's contribution, review, or subsystem audit procedure. Resolve protection for the full change surface, including descendants of sealed paths, before editing. Obtain the permission required for each protected path or document unit.

Read the applicable architecture and naming rules, domain guidance, and exception ledgers. Apply each exception only to its documented scope. For a branch or pull request, follow the series review route as well. Use `inet-code-review` for independent correctness review and apply the project's reporting procedure to defects and rule-backed checklist results.

Run the checks selected by the current procedure with its documented scope, modes, and exit-status meanings. Report compliance against the applicable rules, exception dispositions, checks performed or unavailable, and any outstanding permission. Use the current audit procedure for changing seal status.
