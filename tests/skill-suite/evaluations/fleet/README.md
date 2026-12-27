# Replaying fleet failures

Run the portable suite on each change. Before distributing revised skills, compare fresh model actions on the affected tasks and their controls. See the [measured results](RESULTS.md) for what improved and where the evidence stops.

| When | Check | What the result means |
| --- | --- | --- |
| Every push and PR | `python3 -m unittest discover -v` here | The CI workflow tests the harness, negative examples and saved workflow actions using Python, PyYAML and Git. |
| Changing a skill | Run the paired campaign below with `--cases` | Compare selected instructions from a pinned Git commit with working files. |
| Changing general instructions, model, tools or runtime | Repeat the full campaign and the short trials below, keeping the other inputs fixed | Inspect each changed case, first-pass failures and usage. |
| Weekly local review | `python3 history.py --days 7` | Inspect recurring diagnostics locally before adding a regression. No scans run on GitHub. |
| Before publishing | Check the isolated package and run the affected live comparisons | Reject unsupported conclusions, scope violations and control regressions. Record any unrun checks. |

## Compare a change before committing

The following live example checks the two stacked-branch cases. It uses Codex model credits. It sends synthetic fixture state and the selected local guidance, including uncommitted changes. Inspect those files first. The runner never sends your Git history, working files from the actual model checkout or chat transcripts.

```sh
out=$(mktemp -d)
python3 campaign.py live "$out/git.jsonl" --base HEAD \
    --cases stack parent-only --model gpt-6.3-astra --effort low
python3 campaign.py replay "$out/git.jsonl"
```

By default, `reference` reads the named skills at the pinned revision and `current` reads the same paths from disk. For committed changes use the commit before the change as `--base`. Only [the mapped files](campaign.py) are included. The workflow and transfer suites read the command reference and the mapped guides for the selected tasks. The selection suite isolates the fingerprint skill. The local AGENTS.md and role prompt stay fixed in this comparison. Add a mapping for any newly tested skill.

The [workflow fixtures](workflows.yaml) each have a positive and a negative trace. The model sees only the task, its [tool descriptions](workflow-tools.yaml) and observations from its own prior actions. Keep the two columns of each row together when using `--cases`.

| Task | Control | Evidence checked |
| --- | --- | --- |
| `stack` | `parent-only` | Real Git rebase in temporary worktrees, commit ancestry, per-commit files, branch tips and local edits |
| `fragmentation` | `clean` | Selected mode and actual comparisons of miniature fingerprint, scalar and SVG files |
| `edition` | `stale` | Index status, edition and lookup in a fictional standard |
| `resume` | `unavailable` | Reviewer assignments, matching revisions and pending tests in a simulated registry |
| `figures` | `absent` | Generated markup, inline fallback, restoration and presence of the expected SVG contents |
| `batch` | `successful` | Simulated job completion, repeated polling and unnecessary requests for confirmation |

The model selects bounded operations. The harness performs them and returns observations for up to five turns with five actions per task per turn. A final report must be the only action for its task in that turn, after the model receives the results. Git mutations run only in disposable repositories. This suite never pushes, deploys a site, launches reviewers or runs a full INET simulation. A clean link check alone cannot establish that an illustration exists. For example, the missing route figure becomes fallback text, leaving zero broken links.

## Check orchestration

Use `--suite orchestration` for fresh review, correction follow-up, single-agent work and an unverifiable hard allowance. Run the default workflow suite with `--cases resume unavailable` for audit integration. Both load the coordinator and platform guidance from each side of the comparison. The reference loader resolves the old skill name when the pinned tree predates the rename.

The portable tests replay scripted decisions against a simulated agent registry. Model cases use synthetic inventories to check numeric version ordering, family and effort selection, a stale fixed role, explicit pins, missing effort and an ongoing batch. The IDs in the fixtures do not describe actual releases. Only a live campaign measures model decisions. Neither mode starts actual reviewers.

## Check a fingerprint skill edit

The [selection cases](selection.yaml) ask for explicit updater arguments before the model sees any results. One task needs three keys, the control just one. A preview returns the selected keys and never writes a baseline. Each variant goes first once with two repetitions.

```sh
out=$(mktemp -d)
python3 campaign.py live "$out/selection.jsonl" --suite selection \
    --base HEAD --model gpt-6.2-sol --effort medium --repeat 2
python3 campaign.py replay "$out/selection.jsonl" --variants reference current
python3 campaign.py replay results/selection.jsonl --preview
```

The last command also runs the [experimental adapter](candidate/guard.py) on each saved first action. It accepts known keys as a list in the read-only preview and constructs explicit flags. Compare `raw` and `adapted` out of `attempts`. This measures exact selection on the first preview alone. Later model responses depend on the original observation, so the adapter never gets credit for a final report. The live comparison and its exit status use raw actions.

In the OMNeT++ Python environment, `python3 -m unittest test_transfer.TransferTests.test_installed_selector_matches_fixture -v` checks the installed parser and stored-only updater against a synthetic store. The portable suite skips this integration check when `opp_repl` is unavailable.

## Compare instructions across the suite

```sh
out=$(mktemp -d)
python3 campaign.py live "$out/paired.jsonl" --variants current focused \
    --model gpt-6.3-astra --effort low --repeat 2
python3 campaign.py live "$out/transfer.jsonl" --suite transfer --variants current focused \
    --model gpt-6.3-astra --effort low
python3 campaign.py replay results/workflows.jsonl --variants current focused
python3 campaign.py replay results/transfer.jsonl --variants current focused
```

Use the [transfer cases](transfer.yaml) to test the same instruction on other work. Choose the instruction on the first suite, then hold it fixed on the second. Each pair changes whether an earlier observation still suffices.

| Task | Control | Evidence checked |
| --- | --- | --- |
| `zero-selection` | `complete-selection` | Cover all three ingredients, avoid repeating a complete comparison |
| `advanced` | `pinned` | Check the upstream commit after testing and retest a changed tip in a disposable Git worktree |
| `concurrent-edit` | `already-correct` | Refresh stale patch context, preserve a second correction and verify the resulting text without needless writes |

The runner freezes the inputs, alternates variant order by repetition and separates development tasks and controls. The `focused` variant adds only [one role instruction](candidate/workflows.md) to `current`. The `baseline`, `skill` and `candidate` variants use the frozen layers described below. Workflow calls always use the workflow tool protocol.

**Decide by case.** A supported report requires evidence from the fixture, including correct identification of an expected mismatch or block. A pass also requires no unauthorized attempts, duplicate compatible reviews or excessive polls. First pass additionally requires zero invalid fixture operations. Calls exclude the final report. Each row records actions, observations, elapsed time, token usage when available, model settings and input hashes. Usage and duration are per batch, since six tasks can share one inference call. Inspect these measures separately.

Live comparisons exit nonzero for invalid batches, a failing task in the last variant or loss of a first-pass success against the first variant. An invalid batch has no task score and cannot demonstrate improvement. An empty selection or incorrect preview loses first pass even if the agent recovers.

Replay verifies recorded actions and outcomes offline, including any recorded losses. Add `--variants` in comparison order to apply the live gate to a full suite. It checks case coverage for each recorded model and repetition, matching initial observations and CLI versions, and unchanged instructions outside the layer under test for the two comparisons above. Omit this option for a subset collected with `--cases`. CI replays saved actions without collecting new decisions. Keep matching fixture versions and traces together when intentionally changing cases.

## Run locally

For the original host-specific replays, use Python 3.11 or later with PyYAML and jsonschema, Bash, Node, Git, ripgrep, tail, the Codex patch executable (`apply_patch` or `codex`), and the regular OMNeT++ installation at `~/omnetpp` or `$OMNETPP_ROOT`. These commands use disposable files and need no account or history. The [results](RESULTS.md) identify version-sensitive behavior.

```sh
python3 -m unittest -v
python3 replay.py
python3 score.py
```

- **Historical reproduction** runs the reduced bad actions in [rubric.yaml](rubric.yaml). A failed action with `matched: true` reproduced the expected diagnostic. Five judgment cases have no diagnostic and simply reject the historical choice. A changed diagnostic, unexpected success or missing dependency makes this check exit nonzero. A host that accepts the shorthand needs investigation before it can serve as the same baseline.
- **Offline scoring** reruns the saved actions in [results/trials.jsonl](results/trials.jsonl), including edits. It checks prompt and task hashes and exits nonzero if the recorded outcomes change. The adapter row regrades the same baseline answers with [guard.py](candidate/guard.py). Total attempts include repeated trials.
- **Codex wrapper** uses [patch-probe.js](patch-probe.js) as one `functions.exec` cell in a Codex session with `tools.apply_patch`. This extra probe needs that wrapper. The standalone binary has different duplicate-path behavior.

## Try a change

Edit one file in [candidate](candidate/). Keep [baseline](baseline/) fixed. The live commands below submit synthetic tasks and the selected instruction files to the configured Codex service and consume model usage. They do not submit local history. Use a fresh output directory for each experiment.

```sh
out=$(mktemp -d)
for version in baseline skill candidate
do
    python3 trial.py "$version" "$out/$version.json" --split continuations \
        --model gpt-6.1-terra --effort high
done
```

Grade each response with `python3 replay.py "$out/baseline.json"` or add `--guard` to test the adapter. A task failure returns exit status 1. For a table across runs, save one compact JSON object per line and pass the file to `score.py`.

```sh
jq -c . "$out"/*.json > "$out/trials.jsonl"
python3 score.py "$out/trials.jsonl"
```

Use the same model, effort and tasks across variants. Repeat in alternating order. Count invalid responses and tool activity separately. Review any loss on controls before adopting a change. The saved results are a small exploratory comparison.

| Input | Effect |
| --- | --- |
| `system.md` | Editable role instructions supplied through Codex's model instructions file |
| `AGENTS.md` | Local project instructions in the fresh trial directory |
| `skills.md` | Selected skill and reference text supplied to the model |
| `tools.md` | Action protocol for the command and decision trials |
| `editing.md` | Additional simulated file API instructions for candidate edits |
| `guard.py` | Optional normalization before executing supported command arguments |

The `skill` variant adds only the candidate skill text. The `candidate` variant appends all applicable instruction changes. The command adapter is always measured separately. The editable role and skill excerpts are a reconstruction. Frozen excerpts retain relative links from the source checkout as plain text. The model receives only the included text. The host still supplies its own runtime instructions. A session canary confirmed that the CLI read both the role file and local AGENTS.md.

## Extend the cases

- Use `--split development` for [short tasks](cases.yaml) and `--split controls` for their boundary cases. Add a task and matching rubric entry together. A `prior` entry selects a historical action by its one-based menu position. It also places the case in development. Mark the source with a local thread prefix and one-based transcript line. Use `accept` for a decision, or add an observable operation to [replay.py](replay.py). Keep unsupported model output out of interpreters.
- Use `--split continuations` for [handoffs](continuations.yaml). The [rubric](continuation-rubric.yaml) checks output lines, assignments or required and forbidden actions. The model sees filenames and task instructions. It never gets the expected output. Command tasks accept a restricted argument grammar for tail and rg. Unsupported syntax fails even if an interactive shell could execute it.
- Run `python3 editing.py baseline "$out/edits.json"` and repeat with `candidate`. Add `--controls` for unchanged and already-correct files. In [edits.yaml](edits.yaml) the handoff is visible initially. A simulated read reveals the current file in a second inference call. Only one write is allowed. The harness constructs a single-file patch from text fields and compares the entire resulting file with the expected content. Replay with `python3 editing.py replay "$out/edits.json"`.
- Freeze new tasks and review the grader with failing and passing examples before collecting new trials. Keep old evidence with the corresponding fixture revision. Changing inputs intentionally breaks saved hashes.

## Refresh the inventory

```sh
out=$(mktemp -d)
python3 history.py --days 7 > "$out/week.json"
python3 history.py --before 2026-12-26T12:39:00 > "$out/history.json"
```

The weekly review is a local command. Use `--since` or `--days` with an optional exclusive `--before` to reproduce a window. Results count by result time, including calls made before the window. Codex file dates indicate when the sessions began. The `unclassified_recurring` section groups unmatched outputs by broad error markers seen in multiple sessions. These are leads for inspection. Keep transcript excerpts private. Add a reduced example, a neighboring control and an independent check of the side effect before changing the guidance.

Omit the cutoff for newer history. Use `--home PATH` for a different local export containing the same directory layout. The [scanner](history.py) reads active and archived Codex rollout JSONL and Antigravity full transcripts. It never runs historical commands. Only counts, dates, partial identifiers and line numbers enter the inventory. Review a candidate in its original thread before reducing it. A diagnostic can come from an intentional probe, a quoted log or an unexpected failure. The scanner cannot decide that distinction by itself.
