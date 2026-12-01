# Baseline inventory before review

Record the historical source origin of each file separately from the source revision tested as a comparison control.

## Select files for the requested area

Read committed baseline content at the pinned revisions when local files differ. Record the local edits separately.

Use result metadata and effective model types to select files. For IEEE 802.11, include MAC cases, PHY cases with an 802.11 radio and generic MAC, and mixed cases whose results measure an 802.11 interaction. Record selection evidence and exclusions.

Map statistical cases to their tracked scalar baseline files. Map chart analyses to their configured reference images through export filenames and repository links. Follow the active chart runner's scope. Do not include network diagrams or untracked comparison images as chart baselines. Record cases without a stored baseline separately.

## Find each file's baseline commit

Find the latest commit that changes each selected file at the pinned baseline revision. For example:

```sh
git -C "$baseline_repo" log -1 --format='%H%n%s%n%aI%n%cI' \
  "$baseline_revision" -- "$baseline_path"
git -C "$baseline_repo" rev-parse "$baseline_revision:$baseline_path"
```

Retain the full commit and blob IDs, subject, and author and committer timestamps. Follow renames when resolving the historical file path.

Group the current files by repository and latest baseline commit. Each group lists the commit ID, original subject, author date, and all selected files it covers. Each selected file appears once.

## Recover historical source evidence

Check baseline history, commit messages, run metadata, CI logs, and provenance reports within the recovery limit. Classify source references as recorded origins, comparison controls, or suspected causes.

Record the source ID, original subject, date, and supporting evidence for each documented origin. Mark other origins unknown. Attach evidence per file when a group spans multiple origins or the evidence covers only a partial update.

Order documented source origins by INET commit ancestry. Report missing or incomparable history. Introduce each baseline only when the forward review reaches its own source origin.

