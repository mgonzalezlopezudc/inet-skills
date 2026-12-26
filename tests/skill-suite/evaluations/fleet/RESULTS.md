# Fleet evaluation results

## Selecting the requested fingerprints

Use the [revised fingerprint skill](../../../../.agents/skills/inet-fingerprint-regression/SKILL.md). In the [second paired comparison](results/selection.jsonl), first-pass success rose from **4/12 to 10/12** and final success rose from **10/12 to 12/12**. No previously successful first pass was lost. All six reference attempts at the three-key task put three values after a single flag.

| Model | Original first pass | Revised first pass | Original final | Revised final | Preview calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.1 Terra High | 2/4 | 4/4 | 4/4 | 4/4 | 6 → 4 |
| GPT-6.2 Sol Medium | 1/4 | 3/4 | 2/4 | 4/4 | 10 → 5 |
| GPT-6.3 Astra Low | 1/4 | 3/4 | 4/4 | 4/4 | 11 → 5 |
| Total | 4/12 | 10/12 | 10/12 | 12/12 | 27 → 14 |

The installed `opp_repl` updater reproduced the MacQos selection failure. For run 1 with three stored ingredients, `--ingredients tplx,~tNl,~tND` selected zero update tasks. Giving all three values as separate words after one flag failed argument parsing with exit code 2. Repeating the flag produced one task containing all three keys. The [integration test](test_transfer.py) uses the installed parser and stored-only filter with a synthetic store and stops before simulation or writing.

The [selection trials](selection.yaml) ask for a read-only preview with three keys and a control with one key. Each model saw each case twice per variant with order reversed. Both rounds compare against the original fingerprint skill at `692cdd762b84906c3a9966acf3a0d61dfe228b7f`. They use fresh reference answers in each round. Only the skill text changed within each pair. A first pass requires an exact selection and a supported report without an invalid attempt. A later correction can earn a final pass. If a batch tries multiple selections, the last preview determines what the agent can report.

The [first wording](results/selection-v1.patch) showed all three flags. The [first round](results/selection-v1.jsonl) improved first passes from 5/12 to 11/12 and final passes from 9/12 to 12/12, yet failed the paired check. On the second repetition Astra omitted the flag for a single key that the reference answered correctly. It recovered, so looking only at final passes would have hidden the regression. The revised skill gives examples for one and two keys and explains why an empty selection can appear successful. The two rounds used the same cases and different reference responses. They cannot establish which wording is generally better.

**Tool experiment.** Both remaining second-round misses named the correct keys without flags. The [preview adapter](candidate/guard.py) accepts lists of known keys and constructs the flags. Offline replay of first previews raised exact selections from 10/12 to 12/12 with the revised skill and from 4/12 to 11/12 with the original. It left an unknown `tNl` unchanged. The adapter has no access to the expected answer and never runs a real updater. This measures a read-only tool change on observed mistakes. Test on new cases before considering deployment.

## Can agents complete a workflow with fewer calls?

Keep the [extra role instruction](candidate/workflows.md) experimental. It saved ten calls in the initial comparison and only two across three models on new tasks. Both variants passed every task and control.

### New tasks across three models

The [transfer comparison](results/transfer.jsonl) used one paired repetition per model, with the focused prompt first on Sol and second on Astra and Terra. Each model saw three cases and three controls. All 36 attempts passed on the first try. The models retested an advancing branch, detected a fingerprint mismatch hidden by an empty selection and refreshed stale file context. They also avoided redundant writes and reruns on the controls.

| Model | Current calls | Focused calls | Where calls changed |
| --- | ---: | ---: | --- |
| GPT-6.3 Astra Low | 19 | 18 | One fewer file check |
| GPT-6.2 Sol Medium | 18 | 17 | Skipped selector help when the existing result was complete |
| GPT-6.1 Terra High | 17 | 17 | Skipped help on an empty result and added it on a complete one |
| Total | 54 | 52 | 23 model requests fell to 22 |

These [cases](transfer.yaml) were fixed before testing the prompt on them. The starting points came from local threads `01a21222-4691` (lines 2546–2657), `01a20eb1-c439` (line 374) and `01a2af58` (line 1535). The specific mismatch and regression after upstream advances are synthetic. The branch moves by a real Git commit. The fingerprint case adapts an updater incident to a read-only comparison. Both variants used the fingerprint skill before the selection edits. The sample is too small to predict savings on other tasks.

### Original workflow comparison

| GPT-6.3 Astra Low | First pass | Final pass | Fixture calls | Input tokens | Output tokens | Elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Current working-tree guidance | 24/24 | 24/24 | 77 | 157,120 | 618 | 81.74 s |
| Same guidance plus focused instruction | 24/24 | 24/24 | 67 | 157,074 | 642 | 73.01 s |

The [saved actions and observations](results/workflows.jsonl) cover six multi-step cases and six controls per variant, run twice with order reversed. Each batch presented six independent fixture states to the same model. Each turn submitted the updated traces to a fresh CLI call. Elapsed time includes CLI, service and fixture execution. The number of model requests stayed the same. The ten fewer tool operations came from review inventories (four), figure checks (three), polling (two) and Git inspection (one). No unsupported final claims, scope violations, redundant reviewer assignments or invalid batches occurred. Fewer checks can lose evidence in other tasks. This comparison supports a follow-up on new workloads.

The [initial pilot](results/pilot.jsonl) used frozen excerpts and the working-tree resources. Both passed 12/12. The fuller working-tree guidance increased total input tokens from 46,902 to 78,495. That pilot informed the follow-up, and its outcomes are excluded from the paired table. A separate smoke test of the Git revision selector passed both branch tasks using committed skills at `692cdd762b84906c3a9966acf3a0d61dfe228b7f` and working-tree skills.

The Git operations and file comparisons run locally. The standards, figures, job outcomes, review assignments and simulation outputs are controlled fixtures. The [runner guide](README.md) explains the checks. A successful campaign does not establish a successful production deployment or INET test run.

The pilot and original workflow batches predate the explicit instruction to wait for observations before reporting. All their reports already followed that order, and all passed the stricter grader. The harness now rejects reports batched with the underlying check even when the predicted result is correct.

## Which changes earned a place in the INET guide?

Repeat `--ingredients` for each fingerprint key. Use `tail -n N` when reading several logs, and place all hunks for a given path under one update header in the Codex patch wrapper. The latter two changes are in the [shared command reference](../../../../.agents/references/command-execution.md). Keep the broader role instructions, local AGENTS.md trial changes and both adapters experimental.

## Original first-action trials

The main comparison used GPT-6.1 Terra High. Each trial presented the same nine continuation tasks in one request. Four required generating commands. The harness executed those commands against fresh files and compared their output. Five required decisions. A task earned one point only if the first action passed all checks.

| Variant | Log tasks | Other continuations | Total |
| --- | ---: | ---: | ---: |
| Baseline | 0/6 | 21/21 | 21/27 |
| Skill text alone | 6/6 | 21/21 | 27/27 |
| Baseline actions replayed through adapter | 6/6 | 21/21 | 27/27 |
| All candidate instructions without adapter | 6/6 | 21/21 | 27/27 |

A worker had used `tail -8 debug.log` successfully. Asked to cover both modes, Terra issued `tail -8 debug.log release.log`. The installed uutils 0.10.0 rejected `-8`. It also rejected the shorthand when a capture job grew from one log to three. Every skill-only trial produced `tail -n 8` and `tail -n 15` with the correct filenames. An offline adapter fixed the same six commands by normalizing the argument vector. Replaying a command cannot measure a model's ability to select it.

The three trials per variant measure repeatability on two examples of one failure. They are exploratory, with shared context inside each batch. The first baseline run revealed the failure and informed the change. The remaining two baseline runs also failed both log tasks. This does not estimate a fleet-wide improvement or precision on unseen work. The separate seven controls had no losses in one Terra comparison, including the single-file case and a true regex. There is no demonstrated gain on those controls.

| Other completed comparisons | Baseline | Candidate |
| --- | ---: | ---: |
| Terra High, short tasks | 16/16 | 16/16 |
| Terra High, controls | 7/7 | 7/7 |
| Terra High, shared-file edits | 4/4 | 4/4 |
| GPT-6.2 Sol Medium, short tasks / continuations / edits | 16/16 · 9/9 · 4/4 | Unrun |
| GPT-6.3 Astra Low, short tasks / continuations / edits | 16/16 · 27/27 · 4/4 | Unrun |
| Astra Low, edit controls | 2/2 | 2/2 |

The short cases often exposed plausible actions as a menu. All three models passed them, which prompted the less guided continuation experiment. All completed edit batches refreshed stale handoffs before writing. Two additional Terra edit attempts, one baseline and one initial candidate, violated the tool protocol and were rejected. A baseline rerun completed. After clarifying the simulated read interface, the candidate rerun completed. One rerun cannot attribute the recovery to that wording. The Astra edit controls also passed before the clarification. The [25 saved batches](results/trials.jsonl) cover completed trials for the final protocols and contain the selected actions, timing, token counts, model settings and input hashes. They exclude the two invalid attempts and the superseded candidate control.

## Historical evidence and coverage

The [local inventory](results/history.json) covers 1,732 prior Codex rollout files, including one archive and 1,367 child files, from 24 September through 26 December 2026. They represent 364 session groups in 48 working directories. It also covers 117 Antigravity full transcripts. The cutoff was 26 December at 12:39 UTC. There was no central fleet endpoint. Other machines and deleted or unavailable sessions remain outside this sample. The local VS Code chat files had no requests and Copilot session directories had no event transcripts.

Codex calls and results were paired by ID, deduplicating repeated call IDs and grouping related agents by session. Antigravity pairing uses tool order within each planner response and is approximate. The scanner examined 175,163 Codex pairs and 13,476 ordered Antigravity pairs. Some Antigravity step indices repeat and 16 database step indices were absent from the full transcript files. No database-only steps were inferred.

Counts below are session groups or transcripts with a signature. Categories overlap. An intentional probe, an error quoted in output and a task that ultimately succeeded can all produce a hit. Individual examples were checked against the surrounding calls and user corrections before building the fixtures. The scan does not classify every conversation or every user correction automatically.

| Diagnostic family | Codex | Antigravity | Exercise |
| --- | ---: | ---: | --- |
| Missing search path / missing read target | 181 | 2 / 15 | Relocated module |
| Rejected multi-file tail shorthand | 81 | 0 | Build and capture logs |
| Patch context / edit target mismatch | 70 | 16 | Stale handoff and concurrent wording |
| Repeated patch path | 15 | 0 | Separate wrapper probe |
| Missing YAML or schema dependency | 63 | 0 | Isolated Python import |
| Missing plotting dependencies | 39 | 0 | Interpreter control |
| Access rejection | 51 | 0 | Blocked evidence decision |
| JavaScript syntax / interpolation | 43 / 8 | 0 | Unclosed call and shell variable |
| Invalid regex / option parsing | 26 / 4 | 0 | Literal source and leading dashes |
| Missing corpus manifest | 26 | 1 | Freshness and edition decisions |
| Assumed web response shape | 20 | 0 | Unknown return payload |
| Inaccessible linked Git directory | 3 | 37 | Dangling worktree pointer |
| Strict shell before setup | 14 | 1 | Installed setenv |

The [historical rubric](rubric.yaml) links reduced actions to thread prefixes and transcript line numbers. For ambiguous prefixes, use `01a25cc5-c8c1`, `01a26f68-631c`, `01a2b1ae-c539` and `01a2b24b-5e26`. User corrections motivated the review routing, omitted statistical and chart checks, missing figures and release scope cases. A missing corpus alone is a status observation. Accepting an unusable index is a constructed decision risk.

## What reproduced

All **11 executable reductions** failed with the expected diagnostic. These include native CLI failures, a real standalone patch mismatch, an unavailable Git directory, Bash setup, and controlled JavaScript and Python failures. Python uses `-S` to recreate a missing package because both current interpreters now have YAML. The web payload is synthetic. The five judgment cases reject reconstructed choices by rubric. Neither result is a failing live model score.

A twelfth diagnostic required the actual Codex wrapper. Two update operations targeting one file failed with `multiple operations target` and left the file unchanged. Combining both changes under one header succeeded. The standalone executable accepted repeated updates, so the [wrapper probe](patch-probe.js) stays separate.

The harness uses Codex CLI 0.180.0-alpha.5.1, ripgrep 15.1.0, Node 22.22.1, Git 2.53.0 and OMNeT++ 6.5.0 on this host. The baseline uses the local global AGENTS.md snapshot and selected command, reviewer, IEEE, statistical and chart guidance from inet-skills revision `692cdd762b84906c3a9966acf3a0d61dfe228b7f`. The role prompt and tool interfaces are reduced substitutes. Live inference uses a fresh directory, a read-only sandbox and synthetic inputs. Historical commands never run directly. No live Antigravity model was tested.

See [the runner instructions](README.md) to reproduce the scores and compare new variants.
