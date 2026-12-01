---
name: inet-pull-request-authoring
description: Plan, write, or audit reviewable INET commits and pull requests. Use for commit boundaries, series order, commit messages, and pull request descriptions. Do not use alone for branch reconstruction or implementation correctness review.
---

# INET pull request authoring

Use [project guidance](../../references/project-guidance-discovery.md) to find the active checkout's series, review, contribution, and writing requirements. Apply [command execution](../../references/command-execution.md) for worktrees and checkout enforcement scripts.

## Plan or audit a series

For a plan, map each independent decision to a commit, its prerequisites, affected artifacts, expected behavior or baseline effect, and verification. For an audit, record the exact base and head and assess each commit under the active series and review requirements. Report the rule identifier, evidence location, and correction for each defect. Distinguish missing evidence from a demonstrated violation.

Compare an existing commit with its immediate parent and an uncommitted implementation with its actual base. For a plan, identify the behavior observed on the current revision and the effects assumed from earlier proposed commits.

## Write descriptions for human review

Write for a reviewer who knows the domain and is new to the change. Explain the problem, trigger, mechanism, and resulting behavior without assuming the reader has seen the diff. Introduce implementation details through their roles. Use real examples where available and label hypothetical ones.

In a PR, list commits in review order with links and explain each contribution and the behavior its tests cover. Place an individual Mermaid diagram beside each described test, including controls. Show the setup, stimulus, and observation. Put command details and run records after the explanation or link them from the evidence section.

When previewing with headless Snap Firefox, pass `--profile` a fresh snap-visible directory such as the output of `mktemp -d "$HOME/snap/firefox/common/mermaid.XXXXXX"`.

### Explain each protocol test against the parent

Use the responsible commit's fixture and expectations on both that commit and its immediate parent, including for a commit partway through a series. In the commit body and PR, describe the same setup, action, assertion or required event, and outcome on both revisions. For controls and added coverage that already pass on the parent, explain what they establish.

A parent build error or missing fixture API establishes an execution gap. Record any fixture adaptation and whether it preserves the comparison. Keep the causal explanation in the commit body. Put the exact revision, command, mode, seed, observed result, and logs in the PR evidence. Label source analysis and unexecuted comparisons.

## Publish an authorized pull request change

If the GitHub connector returns `403 Resource not accessible by integration` for an authorized PR create or edit, check the remote state before retrying with an authenticated `gh` account that has the required access. The create example uses a branch in the target repository. For a personal fork, pass `--head "$fork_owner:$branch"`. The qualifier accepts a user account.

```sh
gh pr create --repo "$repo" --base "$base" --head "$branch" \
  --title "$title" --body-file "$body_file"
gh pr edit "$pr" --repo "$repo" --body-file "$body_file"
```

Set `--draft` when requested. After publication, use `gh pr view "$pr" --repo "$repo" --json baseRefName,headRepositoryOwner,headRefName,headRefOid,body` to verify the base, head, and body.
