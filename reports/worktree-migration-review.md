# Worktree migration review · 22 December 2026

**All five reproduced issues were corrected and retested.** The findings below describe the original behavior. The [operating guide](../../worktree-tools/README.md) covers the new commands, recovery procedure and snapshot requirements.

This review covers the [migration plan](../plans/shared-skills-and-worktree-setup.md), [installer](../../worktree-tools/bin/setup-project), project profiles, portable copies and ARDORA helpers in the workspace with INET `fc85ff93b4` and ARDORA `52eea6cc`. All destructive and failure tests used disposable repositories and isolated home directories.

## Companion repositories

Use these sibling checkouts to reproduce the migration with the revision of `inet-skills` containing this report. Each collection has its own local Git history. Standards archives, indexes and per-user configuration remain separate.

| Repository | Initial commit |
|---|---|
| `simulation-skills` | `6a52e9e3f40f9c68eeab5aa4cfb27081584190b3` |
| `standards-tools` | `e4da844504517445bc04e043f7ecd7dbbe3a527e` |
| `ardora-skills` | `c2349e696e51d6c9fdfe523b9c66519027a764b1` |
| `worktree-tools` | `1054528ecc0b28616fb283477872c797796161e8` |

## Verification after correction

| Finding | Change and observed result |
|---|---|
| Edited exclusion | Addition and pruning check complete, unique marker and rule lines. Suffix edits, duplicate rules and changed markers left the file and ownership record unchanged. |
| Standards pin | The copied lookup binds both verified paths. From a temporary home, an incorrect archive override still returned AIS clause A6-4.3.1.3 on page 89. An incorrect processor override still returned JANUS Annex C on pages 39–40. Switching back to live links and removing them succeeded. |
| Wrong checkout | A conflicting inherited root stopped the helper before environment activation. An explicit `--root` and an alias for the same checkout worked. Step1 in the main checkout delivered three packets. |
| Duplicate skill | The installer rejected ignored nested skills both as directories and links. Codex listed the two conflicting skill paths in the reproduction. |
| Missing worktree | `--retire-missing` refused registered, moved, occupied and pending cases. Preview preserved the state file. Retirement left exclusions in place until explicit pruning restored the original bytes. |

The revised suites passed 27 worktree tests and five ARDORA helper tests. The additional pin test verifies that Git metadata changes leave the digest unchanged while adding a source file invalidates it. Shared inputs remain external to snapshots. Check a pin again after an external input changes. The repeat review covered the five reproductions and their regression cases.

## Original findings in priority order

### 1. High · Pruning can corrupt a user edit

[Exclusion handling](../../worktree-tools/bin/setup-project#L473) tests whether the saved block occurs as a substring. When the original file lacks a final newline, the saved block ends at the last character of the rule. A longer edited rule still matches.

Start with `# original` without a newline in Git's `info/exclude`. Install the ARDORA profile, add exclusions and append `-local` to the managed `ardora-native-tests` rule. Remove the installation and prune. The command succeeded, dropped the edited rule and left `# original-local`. The existing round-trip test covers the unedited case.

Require unique complete marker and rule lines before adding or pruning. Check all candidates before publication. Test that an edited rule aborts the operation and leaves both the file and ownership record byte-for-byte unchanged.

### 2. High · A checked pin can use a different standards archive

[Pin validation](../../worktree-tools/bin/setup-project#L255) hashes configured inputs. The [lookup helper](../../ardora-skills/.agents/skills/ardora-standards/scripts/lookup#L4) independently chooses paths under `$HOME/workspace` or from the environment.

With an isolated home and all five real input paths configured outside that home, snapshot creation, pinned installation and check succeeded. The installed helper then failed on `lookup ais status` because it searched the empty home workspace. In a separate fixture, setting `ARDORA_STANDARDS_ROOT` after a successful check made `lookup list` enumerate an unrelated archive. The second probe verifies path selection only. An override present during the check is already rejected.

Bind the pinned helper to the verified processor and archive paths at invocation. Test a relocated workspace and both processor and archive overrides after setup. Keep live overrides available for ordinary development.

### 3. High · The simulation helper can select a different worktree

In a disposable checkout A with valid stub launchers, set `ARDORA_ROOT` to linked checkout B and run A's [with-ardora](../../ardora-skills/.agents/skills/ardora-simulation/scripts/with-ardora#L4) from A. The command ran in A with B's environment. The skill warns users, but the acceptance criterion requires detection before launch.

Compare the canonical current ARDORA root with the override before sourcing any environment. Report both paths on mismatch. Preserve explicitly selected roots outside a checkout and provide a deliberate way to choose another tree.

### 4. Medium · Ignored nested skills escape duplicate checks

Create `scene/.agents/skills/alias/SKILL.md` declaring `ardora-native-tests` and ignore `scene/.agents/`. The [collision scan](../../worktree-tools/bin/setup-project#L356) uses Git's standard exclusions. The check passed all 17 paths. A fresh Codex app-server query for `scene` returned two entries with the same name, one from each directory.

Include ignored skill locations that Codex can discover. Verify names and origins from a nested working directory as well as the repository root. Preserve the unrelated local skill.

### 5. Medium · Removing a worktree through Git can strand ownership

Install a linked tree, add exclusions and remove the tree with Git while its links are ignored. Pruning from the main checkout correctly stops with `reconcile stale worktree first`. The [installer](../../worktree-tools/bin/setup-project#L555) offers no reconciliation action for the vanished tree. The operating guide should also give the safe retirement order.

Provide a previewable way to retire a confirmed obsolete record under the common lock. Refuse pending transactions, moves and ambiguous identities. Never modify a replacement checkout at the old path. Until then, run `setup-project --remove PATH` before `git worktree remove PATH`.

## Original checks and limits

- All 22 worktree tests and four ARDORA helper tests passed. The bundle check matched 32 files. The main checkouts required zero link changes. Codex discovery found all 39 expected INET skills and 17 ARDORA skills at their roots.
- Moving the main repository with a linked tree present succeeded after Git repair, explicit registration of the new common directory and installer repair in both trees. Both checks passed. This exercise used live links.
- A simulated interruption immediately after link creation but before the journal recorded its identity made both recovery attempts stop at the exact ambiguous path. This preserves uncertain ownership as the plan requires. Document how to inspect and resolve that conflict without automatically deleting the link.
- The review did not exhaust every crash boundary, concurrent Git operation or editor approval flow. It did not modify the live profiles or run ARDORA model code.
