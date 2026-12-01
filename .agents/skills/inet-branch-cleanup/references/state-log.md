# Cleanup execution log

Keep a resumable execution log in `ai-logs/executions/`. Put lengthy initial diff analysis in a linked file when needed.

- Record the pinned base and topic, working branch, approved plan, and test scope. Map every original diff region to a change group and its output commits. Retain the old mapping when an approved revision supersedes it.
- Update the coverage ledger after each output commit. Record the remaining regions, open temporary detours with their closing commits, and any approved baseline exception.
- Append the SHA, covered groups, test selector, normalized result, and evidence path for every tested commit or rework attempt. For a behavior change, connect the observed delta to its mechanism and correctness. Record any baseline approval, exact changed expectations, and the commit or pin that carries them.
- On resumption, recover the last validated SHA, unresolved changes or failures, and next step from the log. At delivery, link the final tree comparison, related union test result, and series audit.
