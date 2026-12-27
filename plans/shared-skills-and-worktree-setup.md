# Shared simulation skills and worktree setup

Worktree setup for INET, ARDORA and future OMNeT++ projects. Baseline reviewed on 2026-12-22 against inet-skills `3d850dc`, INET `fc85ff93b4`, ARDORA `52eea6cc74` and Codex CLI 0.179.0 on Linux.

**Maintain each skill once. Select skills when opening a development worktree.** Keep routine use inside Codex's **Approve for me** permissions. A new worktree should need neither a personal list edit nor a copy of the standards archive. A temporary verification checkout should remain untouched.

## Deployment status on 2026-12-22

The main INET and ARDORA checkouts now use live links. See [the operating guide](../../worktree-tools/README.md) for registration, checks, pins and rollback. Other worktrees were left alone. User-level skills stayed in place. The original review baseline and design targets below are retained for comparison.

| Area | Observed result |
|---|---|
| Discovery | Codex app-server found 39 selected skills in INET and 17 in ARDORA. Six simulation skills are shared. INET additionally links six verification and reference files. |
| Packaging | The default portable INET package now has 39 skills, including all six shared methods. Full, skills-only, Codex and Antigravity variants validated. JANUS is available through the separate legacy `janus` profile and ARDORA owns the current guide. |
| Migration | Verified INET copies against `8e4e87c`. Rehearsed archive, installation, removal and restoration on a disposable deployment. Preserved project instructions, local settings, specialist bindings, archives and existing checkout-local tools. |
| Tests | 98 INET tests including the plotting rerun, 27 worktree-tool tests, 5 ARDORA helper tests, 146 processor tests and 27 feature-validator tests passed. The two standards suites used a fresh IEEE index. |
| Behavior | The shared export produced the expected scalar in both projects and an empty result for a missing host. ARDORA lookup returned the expected AIS and JANUS pages. With no `INET_ROOT` override, the ARDORA helper selected the registered OSG-enabled INET build. Step1 delivered three packets and `VdesSlotClock_1` passed in both release (main checkout) and debug (fresh worktree). The debug build emitted 35 warnings. `ldd -r` found no unresolved symbols. The sibling build remains unchanged. |
| INET runners | Strict capability validation passed in the activated OMNeT++ environment. The unit, module and protocol runners each passed one selected test. The transmission-time vector and histogram both passed. The hostautoconf fingerprint (100 s) and statistical comparison (60 min) passed for General run 0. Although the baseline checkout revisions differed, the selected PNGs and scalar file matched the pinned media (`2f7a9832`) and statistics (`c1fc1ce1`) files byte for byte. |
| Follow-up review | [Five findings and retests](../reports/worktree-migration-review.md) cover edited exclusions, pinned lookup paths, stale environment variables, ignored duplicate skills and missing worktrees. |
| Permissions | In isolated VS Code 1.151.1 windows with Codex 26.1215.61830, the skill picker under Approve for me showed the shared result skill and each checkout's own project skill. The opposite project's skill was absent in both cases. The extension's local app-server ran the linked helpers with workspace-write, permitted a local write and refused an external write through a link. The VS Code check did not exercise a model turn or approval escalation. |
| Fresh worktrees | `worktree-open` opened both detached checkouts in an isolated VS Code profile with extensions disabled. A second check required zero changes across 45 INET and 17 ARDORA paths. |
| Automatic selection | In separate `codex exec --approve-for-me --ephemeral` sessions in those checkouts, requests for a release fixture command and a chart comparison command led Codex to read `ardora-native-tests` and `inet-chart-tests`, respectively. Neither request named a skill. Both tasks were read-only. |

The migration covers the selected skill directories and required resources. The main INET checkout's `AGENTS.md` was restored from the unchanged index after verifying the working copy matched the legacy skill repository file. ARDORA now has 17 exact local exclusions in Git's shared `info/exclude`. Unrelated skills remain visible to Git. The worktree installer checks pinned skill content and configured input digests at setup time. It does not isolate a running session from subsequent changes to tools, user-level skills or environment variables. Further method splits remain conditional on use by both projects.

## What changes for the developer

From an existing ARDORA checkout whose common Git directory is already trusted and mapped to `ardora-default`, use Git as usual.

```bash
git worktree add ../ardora-janus -b feat/janus-v2
worktree-open ../ardora-janus
setup-project --check ../ardora-janus
```

`worktree-open` runs `setup-project --ensure PATH` outside the agent session and opens VS Code only on success. A terminal user or someone opening VS Code directly runs `setup-project --ensure .` from the worktree root first. From another directory, substitute the worktree root path for `.` in all examples. Use these commands only for development trees. Ordinary Git operations stay unchanged. Avoid a checkout hook because automated builds, audits and rebases also create worktrees.

### Why retire the copy script

The former `~/bin/setup-worktrees.sh` selected names by hand, removed directories recursively, copied tools and roughly 514 MiB of standards per INET checkout, replaced instructions and authorized direnv. In the main INET checkout, the former working copy of `AGENTS.md` differed from HEAD and matched the skill repository's instructions. Excluding a tracked file cannot protect it. The main and two linked INET checkouts also resolve `info/exclude` to the same file.

The installed compatibility entry point previews explicit paths only. The previous script is archived under `~/.local/state/worktree-tools/setup-worktrees.sh.original`. Keep it for reference only.

## Ownership and discovery

| Proposed source under `~/workspace` | Owns | Visible in |
|---|---|---|
| personal-skills (optional future move) | General writing, research and engineering procedures | Currently real directories in `~/.agents/skills/`, linked only after migration |
| simulation-skills | Reusable OMNeT++ results, event logs, fixture mechanics, protocol audit methods | Selected simulation projects |
| worktree-tools | Proposed installer, launcher and profile validation | User commands on `PATH`, independent of any loaded skill |
| inet-skills | INET launchers, gates, architecture, test selection, Wi-Fi and automotive guidance | INET worktrees |
| ardora-skills | Dual-library setup, native runner, maritime profiles, gateways, DTN, missions and studies | ARDORA worktrees |
| standards-tools | Shared parser, indexing, search, validation and compatibility commands | Explicit tool path for each consumer |
| inet-standards and ardora-standards | Original sources and indexes by domain | Read directly at their real paths |

### Dependency rules

Use a small Python installer and a declarative profile per project. Validate the declared lists and their dependencies. Defer a general package resolver, custom plugin system and Git hooks. Keep profile definitions with their owning collections. Use the user's configuration directory for trusted roots and mappings. Registering a trusted common Git directory once lets its new development worktrees inherit that trust when explicitly opened.

For initial setup, configure the trusted collection paths and map each verified common Git directory to a default profile. Use `inet-default` for the skills-only projection of INET's `default` manifest profile and `ardora-default` for the eleven ARDORA entries. Include required shared skills once by name. Add each extracted shared method to consuming profiles in the same change that removes its old entry. Keep `walkthrough` opt-in and verify both analyzer files exist and are tracked in the active checkout. The default portable profile and live worktree profile have different counts because the latter includes three additional shared procedures.

| Consumer | Allowed dependencies |
|---|---|
| Personal skills | Other personal skills and ordinary tools |
| Shared simulation skills | Shared methods, declared personal skills and independent tools |
| INET or ARDORA skills | Their own collection, shared simulation methods, declared personal skills and independent tools |
| Standards processor | Its runtime libraries and explicit source inputs only |

Reject cycles and cross-project dependencies, including links inside helper scripts. Optional handoffs can be absent. A fresh standalone package must contain its required resources or declare external prerequisites that can be checked without the author's home directory. Keep the six personal skills in place during the pilot. Any later move to a versioned source requires a separate comparison and backup.

Use ordinary `skills/<name>/SKILL.md` paths in new collections. Move existing sources only after adapting manifests, generators, validators, tests, documentation and callers. Keep each project's instructions in its own root. Never copy a collection's `AGENTS.md` into a consumer.

### Selection and routing

Codex scans up to the Git root and supports symlinked skill directories. A common parent above the Git root cannot supply project discovery. Check [Codex skill discovery](https://developers.openai.com/codex/skills/). Use real parent directories and one link per selected skill under `.agents/skills/`. Compare frontmatter names across visible personal, project and nested skills. Preserve existing skills and report collisions before installation.

Keep general names for personal skills, `omnetpp-` for simulator operations, `simulation-` for shared methods, and `inet-` or `ardora-` for project-specific behavior. Preserve established domain names during migration. Test “export an OMNeT++ scalar” against `omnetpp-result-analysis`, “run the ARDORA slot fixture” against `ardora-native-tests` and “review an INET packet change” against `inet-code-review`. Include an unrelated review prompt to check that personal `code-review` still works.

Put project-specific cues in the project skill itself. Current [Codex skill documentation](https://learn.chatgpt.com/docs/build-skills) describes configurations where only names and locations appear initially. Check both the selector and the model's available skills from the root and a nested working directory. Record client version, description settings, disabled skills and context budget warnings. Test explicit selection separately from automatic routing.

### Packaging and runtime capabilities

Use [the INET manifest](../.agents/skill-suite.yaml), [packager](../scripts/package_skill_suite.py) and [validator](../scripts/validate_skill_suite.py) to inventory dependencies. The existing `deployment_inventory()` combines shared files, skill resources, specialist files and deployment files. `core` selects `agent-orchestration` directly. Both `inet-project-guidance` and `inet-test-conformance-audit` require it. Profiles with `specialists: true` supply `MODELS.md` and platform configuration independently of the skill. The current packager writes a fresh output directory. Copying that output over a worktree could replace consumer configuration.

Separate the outputs before deployment.

- **Skill profile.** Include selected entry points, metadata, scripts, schemas and required references. Separate orchestration instructions from specialist configuration at their source. Check the direct `core` selection and both dependency edges. Keep required procedures available and convert optional handoffs to `routes_to` with plain skill names. If a workflow requires an absent capability, identify it before activation. Test ordinary guidance and a single-agent audit without specialist settings.
- **Optional components.** Keep specialist definitions, model settings, Codex configuration and Antigravity bindings in separate package components. Declare their prerequisites and reject incomplete combinations. Preserve the existing full-package option. Verify each platform's discovery separately. Limit the worktree installer to skills and required resources. Full packages go to fresh output directories for separate deployment.
- **External prerequisites.** Resolve tools from explicit paths. For ARDORA, `with-ardora` prefers `ARDORA_ROOT` over the current Git root and `INET_ROOT` over the sibling `inet`. Before running it, compare both resolved paths to the intended checkout and compatible build. Clear stale overrides or supply verified absolute paths for that invocation. Preserve explicit cross-checkout runs when intended. This is a simulation prerequisite, independent of the INET skill collection. Preserve `.envrc` and leave direnv authorization to the user.

Distinguish installation integrity from task readiness. `--ensure` and `--check` require the selected skill files, declared resources, required skill dependencies and profile gates. For INET verify `doc/project/README.md` in the active checkout. Report unavailable task tools separately and block the affected workflow before running it. Missing simulation runners must leave standards lookup usable. A pinned run must verify the complete toolchain for its declared tasks.

At baseline 35 of 38 INET entry points use `../../references/`. A deployed directory link allowed literal access to the shared guidance, but lexical normalization of `..` produced a missing path. Prefer self-contained resources, explicit skill dependencies or installed tools. During transition only, link an individual declared reference at its vacant normalized destination if necessary. Check both resolutions reach the same content. Reject conflicts and remove the temporary link when its last consumer moves. Never mount a shared directory over local content.

Follow references through to executable helpers. For example, `command-execution.md` uses `.agents/scripts/normalize_verification.py`, whose default schema is relative to the resolved script. Keep the adapter and `.agents/schemas/verification-result-v1.schema.json` together in the selected source or package. Pass their resolved paths to consumers. Test a known fixture from a linked skill and from an isolated package with the development checkout unavailable.

### Standards tools before shared skill extraction

Move the parser and tests to `standards-tools` before extracting shared skills. Accept explicit archive and output paths. Preserve existing processor command names and locations for legacy callers through compatibility wrappers in the source suite and full package. A skills-only checkout uses explicitly configured external tools. Test packaged commands without access to the development checkout. Keep archive files in place.

The legacy setup script also copies `bin/inet_spec` and `python/inet/spec`. The current default package omits them. Keep this validator under INET ownership and provide its launcher, modules and adjacent `feature-v1.schema.json` together at an explicit tool root. Test both `validate` and `trace` against the example fixture without development paths. Migrate callers before retiring any local copy. Verify that indexes built by the extracted processor still support the validator's IEEE source records.

The current `bin/inet_process_standards` searches relative to the launcher directory. A link to that file alone can miss `python/inet/standards`. Use a wrapper that invokes the installed executable by its resolved path. Update the manifest's `deployment_files`, processor imports, README examples, skill commands and tests together. Keep the existing package layout functional until its replacement passes. Test IEEE, FlexRay, ISO 11898-1, ETSI ITS and maritime lookups. Build missing indexes in scratch space. For ARDORA check its own archive, then INET and the local RFC collection before seeking external sources. Check unindexed PDFs and report edition gaps.

The original INET `core` profile included `janus-standards` with an outdated archive default. During transition set `standards_root` to the ARDORA archive and `corpus` to its `processed/janus` directory. Transfer the guidance for ANEP-87 Edition A Version 2 to `ardora-standards`. Update callers before removing the old skill from INET core. Offer the ARDORA lookup command explicitly to former callers without introducing an INET skill dependency on ARDORA. Preserve `ARDORA_STANDARDS_PROCESSOR` and `ARDORA_STANDARDS_ROOT` when changing the lookup default. Verify document identities, page counts, hashes and freshness. Test missing and stale corpora even when processor status exits zero.

## Installer contract

| Operation | Behavior |
|---|---|
| `setup-project PATH` | Preview profile, mode, link changes, conflicts and prerequisites without writing |
| `--profile NAME` | Select a trusted profile for an unregistered checkout. Changing an existing assignment requires explicit `--reassign` with the reviewed profile. |
| `--ensure` | Preflight the selection and create missing links. Repeat runs make no changes once consistent. |
| `--check` | Read-only validation. Return nonzero for conflicts, missing installation requirements, broken links, unexpected profiles or incomplete transactions. List task-specific readiness warnings separately. |
| `--repair` | Rebind a verified moved checkout first, in a separate transaction. Otherwise reconcile an agreed manifest change, including obsolete links. Preserve manual replacements. |
| `--remove` | Remove verified owned links using saved records even if the source is missing. Preserve source files. |
| `--recover` | Reconcile an interrupted operation from its journal under the original locks. Preserve ambiguous changes. |
| `--mode live` or `--mode pinned --pin ID` | Select a trusted source set. Existing mode or pin changes require a reviewed repair. |

Use one action per invocation. Without an action, preview only. Preview a repair or removal with `--dry-run` and its action. Apply a changed assignment with `--repair --reassign --profile NAME`. Ensure may restore missing links for an unchanged selection. Report obsolete links or changed targets as requiring repair. Only recovery can modify an incomplete transaction. Removal and recovery use verified local records independently of remote selection or source availability. Clear the active assignment after successful removal.

### Resolve the project and protect local files

1. Require `PATH` to resolve to a worktree root. Reject inherited Git overrides that redirect repository discovery, the index or the worktree, including `GIT_DIR`, `GIT_COMMON_DIR`, `GIT_INDEX_FILE` and `GIT_WORK_TREE`. Verify the resolved root, private Git directory and common directory against the requested path and Git's worktree registration. Reject bare repositories and mismatches before selecting a profile or writing files. Remote URLs identify candidates only. Require a trusted checkout before applying changes or launching it. Keep installer code, trusted source mappings and profile definitions outside the consumer tree.
2. Select by verified worktree assignment, explicit profile, registered common directory, then recognized remote URLs. Normalize known SSH and HTTPS aliases. INET's fork and upstream can identify the same family. Unknown remotes alone are insufficient. If automatic signals disagree, stop and show the conflict. Resolve it with an explicit trusted profile for a new checkout or a reviewed reassignment for a registered tree. Record the decision and recheck if those signals change.
3. Keep ownership records in the user's state directory keyed by worktree identity. Verify private and common directory identities and canonical checkout path. Use absolute targets for installer-created links so a change of checkout depth cannot redirect them. A recreated directory at a familiar path cannot inherit ownership by name.
4. Preflight the union of old and proposed destinations against Git's index and HEAD. Check tracked ancestors and descendants, staged deletions, unmerged paths and symlinked parents. Inspect dangling links without following them. Confine link destinations to the worktree and resolved sources to trusted roots. Never adopt or replace an unmanaged file. For owned links compare the literal target and saved filesystem identity including change time. Preserve mismatches even if the target text agrees. Filesystem metadata cannot prove provenance after identity reuse. Stop on uncertainty.

### Git operations and concurrent worktrees

An ignored link can disappear during a branch switch. A disposable test showed Git replacing the link with a tracked directory and leaving it absent after switching back. The external source survived. In an open session run `setup-project --check .` after a switch, rebase or merge. Leave tracked content in control, report the collision and use `--ensure` only once the path is vacant and untracked. Reload the session after changes. There is no automatic check inside an already open editor.

For a planned move, finish recovery first and record the selected profile, mode and pin. Use `git worktree move` for a linked checkout when supported. If the main checkout moves, check linked worktrees from the new root and run `git worktree repair` there if needed. Resolve broken Git registrations separately before invoking the installer. Recheck the trusted common directory mapping and the build environment after any move.

For an already managed tree, preview `setup-project --repair --dry-run NEW_ROOT`. Apply with `setup-project --repair NEW_ROOT` only after verifying the same private and common directory identities, Git registration and owned links. Rebind the saved path without changing profile or pin. If the common directory moved, verify its trusted mapping separately and reconcile every affected registration before resuming setup. If identity changed, as can happen across filesystems, preserve existing entries and require explicit reconciliation. For a planned copy across filesystems remove owned links first, then select the saved profile and mode explicitly at the destination.

To uninstall skills, run `setup-project --remove PATH` while the checkout still exists and inspect remaining files. This leaves the checkout in place. To retire a **linked** worktree afterward, use `git worktree remove PATH` from another checkout. Git cannot remove the main worktree this way. Git can refuse removal with visible untracked links or delete ignored links without notifying the installer. If the tree disappeared first, reconcile its stale record against the common repository's worktree list and private Git directory. Retire only a confirmed obsolete registration after checking for pending recovery and moves. Never delete files at a reused path or force removal to bypass unrelated changes.

Key locks and journals by verified directory identities so moving a directory cannot bypass them. For mutations take a shared lock for the common repository before the per-worktree lock. Exclusion edits, common-directory relocation and their recovery take the common lock exclusively, then lock affected worktrees in stable order. Check for unfinished common and worktree transactions under lock. Block ordinary mutations while either requires recovery. Previews, dry runs and checks must leave no new files, including locks or state. Report a busy or inconsistent snapshot if they cannot obtain a stable view. Revalidate under lock before applying any preview. Routine setup, repair and removal leave Git configuration and `info/exclude` alone. Show untracked paths so users can avoid staging links. Preserve existing broad exclusions pending a separate review.

Offer separate `--add-excludes` and `--prune-excludes` actions with `--dry-run` support for exact, root-anchored, escaped exclude rules. Show all affected worktrees, including those where a rule could hide an unrelated file. Re-read registrations and actual links under lock. Prune only owned rules with no remaining users. Resolve moved or stale registrations before pruning. Preserve unrelated edits and reject a redirected exclusion file. Test effective rules with `git check-ignore`. These locks coordinate installers only. Require a quiet checkout during mutations and stop on detected external changes.

### Recover every operation

Write a durable transaction record outside the worktree before mutation. Capture each path's before and intended after state, including absence, link target, known identities, file digest, permissions, backup location, profile and previous ownership records. Include shared exclusions if that separate operation is requested. Keep their transaction and ownership state at common-directory scope.

Create links without overwriting. For replacement or removal, move the current entry to a unique vacant location on the same filesystem. Check identity before the move and compare device, inode, type and target afterward. A rename can change the change time. Retain the entry through commit. Install new links with no-overwrite semantics. Record staging paths before use and observed identities after creation. Stop on unexpected entries. Verify the final selection, atomically publish ownership state, then clean up confirmed staging files. Recovery before publication rolls back in reverse order. After publication finish cleanup. Use a transaction identifier in the published state, including a removal marker, to distinguish the two cases.

| Interrupted action before state publication | Rollback when state still matches this operation |
|---|---|
| Create | Remove only the confirmed new link and any newly created, still-empty directories |
| Replace | Restore the saved entry only to a vacant, untracked path after removing any verified replacement. Refresh its ownership record. |
| Remove | Restore the staged link only to a vacant, untracked destination. Refresh its ownership record. |
| Migrate legacy copy | Restore the verified backup to a vacant path with its original permissions |
| Edit shared exclusions | Under the common lock, reverse only the owned change after checking current dependents |
| Rebind a moved checkout | Restore prior registration records and mark them as requiring reconciliation. Do not move the checkout or act on the former path. |
| Prepare state | Keep the prior selection, refresh identities changed by rollback and retain the journal until verification succeeds. |

Preserve any unexpected or ambiguous state, including an addition interrupted before ownership could be confirmed. Report the exact conflict. Never replay a stale journal over a fresh user edit. If a checkout moved during a transaction, verify its registration and identities again before resolving journaled worktree-relative paths against the new root. Refuse recovery on an identity mismatch. Never replay changes at an abandoned path.

## Permissions and reproducibility

Use the [Codex workspace-write sandbox](https://developers.openai.com/codex/sandboxing/) for normal work. Run setup in the user's shell before the agent starts. Keep external scripts and indexes read-only to consumers. Write outputs and caches to the active project or writable temporary locations. Open the source collection for editing. Build updated indexes in a fresh directory, validate them, then replace the selected corpus separately.

For Python tools such as `inet_spec`, set `PYTHONDONTWRITEBYTECODE=1` in the consumer launcher or invoke Python with `-B`. Verify the launcher in a clean environment with no inherited cache settings and an initially cache-free, writable disposable source. Compare directory entries and file contents before and after. The regression block below suppresses bytecode itself and cannot establish this property.

[Approve for me](https://learn.chatgpt.com/docs/sandboxing) determines how eligible requests are reviewed. Record the actual sandbox, writable roots and approval setting separately. Avoid opening external collections as additional writable roots in the consumer session. Test both direct and linked access. If an operation requires external writes, redirect its outputs or perform that maintenance in a separate source session.

| Mode | Source and update behavior | Verification |
|---|---|---|
| Live, default for development | Link to reviewed editable sources. Subsequent reads can see uncommitted changes. | Recheck dependencies and discovery in a fresh session. Record revisions and content digests for dirty or unversioned inputs. |
| Pinned, for published studies, audits and CI | Select an immutable package or a dedicated read-only snapshot verified by commit or content digest as applicable. Update only by explicit selection. | Verify all transitive resources, tools, profiles and data inputs for the selected tasks before use. Reject drift and missing pins. Never fall back to live paths. |

Record mode in the ownership state. A normal open must respect an existing pin. Test by changing a disposable live source. Both live consumers should see the change after reload while the pinned selection retains its original content. Isolate user-level dependencies outside the pin for reproducible runs.

For pinned standards lookups, record the edition and source digest. For indexed queries also record the processor version and index digest. Keep referenced snapshots available when publishing a refreshed index. Resolve environment overrides and command paths before checking the pin. Reject or isolate any override that selects an unverified processor, archive or helper.

For a read-only verification checkout, launch from a separate analysis workspace. Keep installer state and outputs there or in user storage. Pass an explicit checkout path and revision to tools that support them. The current ARDORA `inventory.py` requires the checkout root as its working directory. Run it in a subshell there using an absolute script path, `--revision` with the full commit ID and absolute paths for external CSV files. No setup in the inspected tree is needed.

## Implementation sequence and acceptance targets

| Phase | Deliverable | Exit check |
|---|---|---|
| 1. Inventory | Reconcile the [55 proposed dispositions](#skill-dispositions) with actual sources, local deployments, resources, metadata, callers and edits. | Every path has a known owner or is marked unmanaged. |
| 2. Boundaries | Define dependency directions, naming, routing, profiles and modes. | Reject cycles, missing installation requirements and cross-project skill imports. Report missing task tools separately. |
| 3. Standards | Separate the processor, correct archive discovery and preserve existing callers. | AIS, JANUS, IEEE, FlexRay, ISO 11898-1 and ETSI ITS queries and negative controls pass in isolation. `inet_spec` accepts the new IEEE index and rejects the mismatched revision. |
| 4. Components | Split skills, resources, agent bindings and settings in package generation. | A skills-only selection leaves local settings intact. Verification fixtures pass with its own adapter and schema. The full package still validates. |
| 5. Installer | Implement preview, selection, ensure, check, repair, remove and recovery, including separate exclusion management. | Filesystem, branch-switch, interruption and concurrency tests pass. |
| 6. Pilot | Use disposable worktrees with current layouts, a shared reference and an ARDORA helper. | Repeated setup, repair and removal preserve unrelated files. Rehearse rollback. |
| 7. Extract | Pilot scalar export from `omnetpp-result-analysis`, then migrate one shared method at a time. Update generators and callers before retiring old paths. | Both consumers export the expected scalar and detect an empty result. Pinned output stays unchanged. |
| 8. Discovery | Add `worktree-open` and test fresh CLI and VS Code sessions. | Correct routing, no Full access requirement, no changes to temporary verification trees. |
| 9. Migrate | First rehearse migration and restoration on a disposable legacy copy. Disable legacy cleanup for each selected tree before touching it. Back up, migrate and verify one tree at a time. | Confirm project guidance, normal project commands and unrelated local edits survived. |
| 10. Retire | After migrating callers, make the old script print usage without arguments and preview only explicitly supplied worktree paths. | No implicit batch updates, recursive deletion, worktree list editing, archive copying or direnv approval. |

## Acceptance and rollback

Run these checks in disposable repositories first. Record tool versions, selected profiles, commands and observed results for each platform tested.

- **Isolation.** Test ARDORA with a sibling `inet` and again without one. Check defaults with both root overrides unset, explicit valid and invalid paths, and an inherited `ARDORA_ROOT` pointing at a different valid checkout. Require the simulation workflow to detect unintended selection before launch. A missing build must block simulation without preventing standards lookup. Include an INET checkout, two linked trees and an unknown clone. Verify the exact skill names in fresh CLI and VS Code sessions. Check that INET-only skills stay out of ARDORA and vice versa.
- **Selection.** Test matching fork and upstream aliases, conflicting remotes, explicit selection and reassignment. Verify that preview and check leave state unchanged. Run the routing examples with both personal and project skills visible. Reject duplicate names. Leave unknown clones untouched until trust and profile are established. Reassign a registered checkout, then take its source offline and remove the selection.
- **Git transitions.** Switch from an ignored skill link to a branch tracking that directory and back. Check the external source hash, refuse installation over tracked files and recover the missing link on ensure. Repeat with merge and rebase conflicts. Race exclusion updates in two trees. Verify that removal leaves the rules intact and explicit pruning succeeds only after the last user releases a rule.
- **Audit scope.** INET's current audit permits limited implementation tracing. Keep that permission out of shared criteria. Exercise the ARDORA test-only workflow with just the selected tests, allowed helpers and standards available. Require a report of unresolved observation boundaries when implementation evidence is excluded. Confirm that the inspected tree and its Git state remain unchanged.
- **Recovery.** Interrupt every journaled action before and after the filesystem change and before and after publishing state. Recover twice. Repeat with an intervening user edit and confirm it survives. Interrupt a shared exclusion edit and verify that another tree's setup waits for the lock and then refuses pending recovery. Test live edits, pinned content drift and missing transitive resources. For a pinned standards lookup, point `ARDORA_STANDARDS_PROCESSOR` and `ARDORA_STANDARDS_ROOT` at unpinned alternatives in separate tests. Verify neither is used.
- **Target selection.** Request tree B while `GIT_DIR` and `GIT_WORK_TREE` refer to A. Repeat with an alternate index, a missing checkout inside a parent repository and a bare repository. Require refusal without changing either tree or installer state.
- **Moves.** Move a linked checkout to a different directory depth. Move the main checkout with the linked tree still present. Verify Git registration, link targets, profile, pin and shared exclusion ownership after each move. Test refusal on a copied checkout with different identities. Interrupt a repair, move the tree, reuse its former path and verify recovery leaves the replacement untouched.
- **Filesystem safety.** Include paths with spaces, a dirty tracked `AGENTS.md`, unmanaged skills, a dangling link, a redirected parent, a name collision, a missing dependency and a partial install. Compare file hashes, link targets, Git status and shared exclusions before and after. Exercise concurrent ensure, repair, removal and worktree relocation. Test ordinary Git removal with visible and ignored links, a missing tree, and reuse of the same path by another worktree. Confirm that stale ownership cannot transfer.
- **Scalar export.** Use a synthetic `.sca` run named `probe` containing `packetsReceived:count` values 3 and 9 for `Net.host[0].app[0]` and `Net.host[1].app[0]`. Run the shared skill's query and CSV-R export for host 0 from both projects. Require exactly one scalar row with the expected run, module, name and value 3. Repeat with absent host 2 and require the workflow to flag the empty result even if the command succeeds.
- **Behavior.** Resolve resources both literally and after path normalization. Run `lookup ais get clause A6-4.3.1.3` and `lookup janus get clause C` through the selected ARDORA helper. Expect M.1371-6 page 89 and ANEP-87 A v2 Annex C pages 39–40. Check that the ARDORA inventory accepts a complete CSV and rejects a missing row with the exact path. Use the `ardora-simulation` Step1 example with matched libraries and run 0. Expect three deliveries. Verify no writes beside external tools.
- **Permission boundary.** Repeat the CLI probe in a temporary project and a real VS Code session using Approve for me. Distinguish automatic approval, explicit prompts and denial. Require routine discovery, lookup and analysis without Full access. Use disposable targets for negative write checks.
- **Regression.** The commands below apply to the current source layout. Use Python 3.11 or newer with PyYAML and jsonschema. Carry the processor tests into the new package. Validate each selected package in a fresh directory outside the checkouts. Report skipped tests and unmet dependencies separately. For a separate readiness check, add `--project-root ../inet --check-tools --strict-capabilities` to the deployment validator invocation from inet-skills. Capture the validator interpreter with `command -v python3` before activating OMNeT++ and the selected runner environment. Invoke that interpreter explicitly. Check executable paths because the current validator searches `PATH` and checkout binaries as well as the package.

```bash
set -e
export PYTHONDONTWRITEBYTECODE=1
cd "$HOME/workspace/inet-skills"
python3 scripts/validate_skill_suite.py --root . --check
python3 -m unittest discover -s tests/skill-suite -p 'test_*.py' -v
# Run the plotting integration explicitly in its required environment.
(source "$HOME/omnetpp/setenv" -q && python3 -m unittest discover -s tests/skill-suite -p 'test_plot_vector.py' -v)
(
  export INET_STANDARDS_CORPUS="$HOME/workspace/inet-standards/processed/ieee"
  export INET_STANDARDS_PAGES="$INET_STANDARDS_CORPUS/documents/ieee80211-2024/pages"
  PYTHONPATH=python python3 -B -m unittest discover -s python/inet/standards -t python
  python3 -m unittest discover -s python/inet/spec -p 'test_*.py'
)
scratch=$(mktemp -d)
python3 scripts/package_skill_suite.py --root . --profile default --output "$scratch/deployment"
python3 scripts/validate_skill_suite.py --root . --check --deployment-root "$scratch/deployment"
cd "$HOME/workspace/ardora-skills"
python3 -m unittest discover -s tests -v
```

For legacy copies, first compare against the original deployed version where available. Treat uncertain provenance as unmanaged. Inventory `.agents`, `.codex`, `.antigravity`, both instruction and model files, the two launchers and Python packages, `standards`, `.envrc` and the shared exclusions. Preserve local settings and tracked files. A separate, reviewed migration moves only verified legacy copies to backed-up storage before ordinary installation. Record hashes, permissions and symlink targets outside the worktree. Check that historical archive copies contain no unique material before retiring them.

The old setup copied skill maintenance instructions over INET's routing page for `doc/project/`. Compare HEAD, index and working copy before migration. Flag a mismatch for separate reconciliation and leave the file untouched. Verify the intended project guidance is available before marking that tree migrated.

To roll back a completed migration, remove verified owned links, restore reviewed backups only to vacant destinations, restore the previous profile state with refreshed identities and recheck both worktrees. If any path has changed since setup, preserve it and report the conflict. Keep the previous package and launch path available until the pilot passes. Never re-enable destructive cleanup as part of rollback.

## Pre-implementation review baseline

| Check | Evidence at review | Still to verify |
|---|---|---|
| INET | Validator accepted 38 skills. The isolated default package validated with 37. | Test skills-only and full deployments after separating components. |
| Walkthrough | Packaging with `--profile walkthrough --project-root ../inet` stopped at the capability check. The checkout lacks `examples/ieee80211/analysis/wifi_analysis.py` and its adjacent `README.md`. | Verify successful packaging in a checkout with both files. |
| Regression | 96 of 97 INET tests passed in the default environment. The skipped plotting integration passed under OMNeT++. All three ARDORA tests passed. | Repeat after each extraction and add installer tests. |
| INET task tools | With OMNeT++ activated and the original validator Python, strict tool checks reported seven missing required commands, `opp_repl` and six `opp_run_*_tests` runners. The activated Python lacked PyYAML. | Repeat with the intended runner environment. Verify the executable paths and imported module before running the affected tasks. |
| ARDORA inventory | At `52eea6cc74` the helper accepted a complete 364-row CSV and rejected a 363-row CSV naming the omitted path. | Repeat from the deployed skill. This checks inventory completeness only. |
| INET feature validator | All 27 `inet_spec` tests passed with the local IEEE corpus. An isolated copy validated and traced the example. With default Python settings, validation wrote two `.pyc` files beside the modules. | Repeat with freshly generated indexes and confirm the installed launcher leaves its source unchanged. |
| Scalar export | `opp_scavetool` returned the requested scalar and excluded the second host. The absent host produced a header-only CSV with exit status zero. | Verify both consumers detect the empty export after extraction. |
| Standards | 132 processor tests passed with 14 skipped without corpus settings. All 146 passed with the local IEEE corpus and pages. Both ARDORA lookup examples returned the expected documents and pages. | Repeat against the extracted processor and all supported archives. |
| ARDORA environment | With stub launchers, sibling discovery worked, a missing sibling failed and explicit `INET_ROOT` restored operation. A valid stale `ARDORA_ROOT` silently selected another checkout. | Confirm intended roots and loaded libraries in a real Step1 run. |
| Relocation | In a disposable repository, moving a linked checkout to a deeper directory broke a relative link. The absolute link survived. Moving the main checkout broke the linked Git registration until `git worktree repair`. | Verify installer rebinding and pin retention. |
| Git targeting | In two disposable repositories, inherited `GIT_DIR` and `GIT_WORK_TREE` made `git -C B rev-parse --show-toplevel` return A. | Check the installer rejects the mismatch before mutation. |
| Git and links | A branch switch removed an ignored link. Git refused to remove a disposable worktree with an untracked link, then removed it once the link was ignored. The source survived. Linked trees shared exclusions. Literal and normalized reference paths differed. | Installer behavior under these conditions and recovery after interruption. |
| Permissions | A CLI sandbox probe exercised external links. | Fresh CLI and VS Code discovery and approval behavior with the proposed layout. |
| Migration | Design only. | All ten phases, including rehearsal and restoration. |

## Skill dispositions

These are proposed destinations for the 55 current entry points. **Keep** leaves ownership with the current collection. **Share** moves the reusable skill to simulation-skills. **Split** extracts only the common procedure once both consumers demonstrate a need. **Merge** consolidates overlapping guidance under one owner.

Before moving anything, record each source path and revision or content hash, deployed variants, required and optional dependencies, scripts, references, metadata, agent bindings, callers, replacement paths and validation commands. Include generated files and their generators. Review discrepancies with the owner before changing a deployment.

### Personal

| Current skill | Proposal | Scope |
|---|---|---|
| `code-review` | Keep | General review criteria. Put INET routing cues in `inet-code-review`. |
| `experiment-design` | Keep | General study design. |
| `matlab-numerical-review` | Keep | MATLAB numerical checks. |
| `results-analysis` | Keep | Interpretation of evidence across disciplines. |
| `scientific-review` | Keep | Scientific validity and limitations. |
| `technical-writing` | Keep | General writing and editing. |

### INET

| Current skill | Proposal | Scope |
|---|---|---|
| `etsi-its-standards` | Keep | ETSI ITS editions and references. |
| `flexray-standards` | Keep | FlexRay archive and citation rules. |
| `ieee-standards` | Keep | IEEE archive selection. |
| `ieee80211-standards` | Keep | Wi-Fi editions and clause mapping. |
| `inet-80211-packet-debugging` | Keep | Wi-Fi packet paths. |
| `inet-80211-regression-testing` | Keep | Wi-Fi scenario selection. |
| `inet-80211-walkthrough-writer` | Keep | Separate profile, analyzer, template and validate_walkthrough.py. |
| `agent-orchestration` | Shared | Keep project bindings separate from global guidance. |
| `inet-architectural-requirements` | Keep | INET architecture rules. |
| `inet-baseline-review` | Keep | Project baseline decisions. |
| `inet-branch-cleanup` | Keep | INET history policy. |
| `inet-branch-cleanup-simple` | Keep | Limited cleanup workflow. |
| `inet-branch-rebase` | Keep | INET rebase checks. |
| `inet-branch-rebase-simple` | Keep | Limited rebase workflow. |
| `inet-build-debug-modes` | Split | Share build mode checks. Keep INET targets. |
| `inet-chart-tests` | Keep | Chart fixtures and runner. |
| `inet-cmdenv-log-analysis` | Split | Share log filtering. Keep component examples. |
| `inet-code-authoring` | Keep | Coding conventions. |
| `inet-code-review` | Keep | INET rules alongside personal review guidance. |
| `inet-devin-review` | Keep | Repository review workflow. |
| `inet-fingerprint-regression` | Keep | Fingerprint policy and select_update.py. |
| `inet-lldb-debugging` | Split | Share LLDB procedures. Keep launch paths. |
| `inet-ned-ini-analysis` | Split | Share NED and configuration resolution. Keep project paths. |
| `inet-opp-repl` | Split | Share REPL use. Keep INET startup. |
| `inet-packet-tag-debugging` | Keep | INET packet APIs. |
| `inet-pcap-tshark-analysis` | Split | Share capture analysis. Keep INET capture configuration. |
| `inet-project-guidance` | Keep | Default routing with optional delegation. |
| `inet-protocol-tests` | Split | Share fixture mechanics. Keep protocol harness. |
| `inet-pull-request-authoring` | Keep | Repository publication conventions. |
| `inet-regression-testing` | Split | Share comparison methods. Keep suite selection. |
| `inet-simulation-run` | Split | Share run checks. Keep INET launcher. |
| `inet-statistical-tests` | Split | Share statistical procedures. Keep fixtures and thresholds. |
| `inet-test-conformance-audit` | Split | Share evidence criteria. Keep implementation tracing conditional on the requested scope. Check `render_audit.py` schema before reuse. |
| `inet-unit-tests` | Split | Share reusable fixture checks. Keep INET runner. |
| `janus-standards` | Merge | Transfer to ardora-standards with a transitional opt-in. |
| `omnetpp-eventlog-analysis` | Share | First extract the required `inet-cmdenv-log-analysis` procedure or move the INET handoff into the project profile. |
| `omnetpp-result-analysis` | Share | Pilot scalar export. Separate INET examples. |
| `omnetpp-result-plotting` | Share | Move inspect_results.py and plot_vector.py with plotting tests. |

### ARDORA

| Current skill | Proposal | Scope |
|---|---|---|
| `ardora-conformance-audit` | Split | Use shared criteria. Keep inventory.py and audit scope. |
| `ardora-dtn` | Keep | DTN profiles and evidence. |
| `ardora-experiments` | Keep | Maritime studies using personal design guidance. |
| `ardora-gateway` | Keep | Gateway behavior. |
| `ardora-maritime-radio` | Keep | Maritime radio profiles. |
| `ardora-missions` | Keep | Mission scenarios. |
| `ardora-native-tests` | Split | Reuse fixture checks. Keep native runner. |
| `ardora-simulation` | Split | Reuse run checks. Keep with-ardora and library matching. |
| `ardora-standards` | Keep | Own JANUS guidance and lookup. |
| `ardora-standards-evidence` | Keep | Evidence catalog conventions. |
| `ardora-underwater-links` | Keep | Underwater scenarios. |
