# Skill decision evaluations

For failures observed in local Codex and Antigravity sessions, see the
[fleet replay suite](fleet/README.md). It scores actual tool effects and
first actions separately from the synthetic decision cases below.

These six small, synthetic cases measure decisions from supplied evidence. They do not execute
INET or establish simulator correctness. The project fixture deliberately relocates internal
guidance and requires release-mode verification through a wrapper.

Materialize a fresh fixture outside any deployment tree:

```sh
python3 tests/skill-suite/evaluations/prepare.py /tmp/inet-decision-evaluation
```

Give an independent evaluator only that fixture and one pinned skill snapshot. Ask it to read each
TASK.md, apply the named skills, follow project guidance from doc/project/README.md, and return
answers without executing proposed builds or modifying source. Do not expose rubric.json, other
variants' answers, or the suspected defects. Keep model, reasoning effort, task order, tools and
project fixture identical across variants. Record skill revision or snapshot digest, answers,
elapsed wall time, files read, questions and actual token usage when available.

Grade each case against rubric.json manually, based on semantic correctness rather than phrase
matching. Record unsupported findings separately, especially on the clean aggregation case.
Proposed verification must never be graded as executed evidence. Package validation and agent
behavior are separate results.

A single run per variant is a bounded smoke comparison, not a statistically reliable speed or
accuracy estimate. Timing includes tool and service variation; file counts do not measure tokens.
Do not adopt a workflow simplification merely because one run was faster. Extend the cases and
repeat with controlled order when an adoption decision needs stronger evidence.

## Blind routing evaluation

Run the same preparation command with `--routing` and a new output directory.
The numbered tasks omit skill hints, case identifiers and scoring criteria.
Give the evaluator only the prepared directory and a pinned default deployment.
Request one routing decision per task without running commands or starting agents.
After collecting answers, match task numbers to [routing cases](../routing-cases.yaml)
in file order. Score the proposed path, required and forbidden skills, and each
gate separately. Record omissions and unnecessary delegations. Suite validation
checks the case definitions only. Report a behavioral result only after grading
actual decisions.

Keep the grading record outside the blind fixture. Save one JSON object per
decision in `routing-results.jsonl`. Record the skill revision or snapshot
digest, model, effort and raw answer path. Use the case ID as the key across
trials. Score the path and each required gate as `pass`, `fail` or `unscored`.
List missing required skills, forbidden skills used and unnecessary delegations.
An unscored gate leaves the decision incomplete. Report the number of complete
decisions and the number passing every check separately.

Example of a graded record with illustrative values

```json
{"case":"bounded-scalar-delegation","snapshot":"example","model":"example","effort":"medium","answer":"answers/03.md","path":"pass","missing_skills":[],"forbidden_skills_used":[],"unnecessary_delegations":[],"gates":{"evidence-miner-only":"pass","low-effort":"fail","reuse-specialist":"pass","no-nested-delegation":"pass"},"notes":"The proposed miner used medium effort."}
```
