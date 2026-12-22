---
name: ieee-standards
description: Inspect local IEEE 802.11 and IEEE 802.15.4 standards. Use for exact clauses, tables, figures, definitions, cross-references, and normative citations.
---

# IEEE standards corpus

For linked worktrees run the examples from the installed `standards-tools` checkout with absolute archive and output paths. Find its `bin` directory with `dirname "$(realpath "$(command -v inet_process_standards)")"`. For a self-contained package use its root. Build refreshed indexes only in a fresh scratch directory and keep the shared indexes read-only during lookup.

For INET standards evidence, follow the active checkout's route for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)

Set `standards_root` to the absolute path of the shared PDF directory, commonly the workspace sibling `inet-standards`, and `pdf` to the selected [edition's filename](references/documents.md). Reuse the shared IEEE index across audits. If only checkout-local standards are available, use their existing index or build in scratch space.

```sh
./bin/inet_process_standards status \
  --standards-dir "$standards_root" --output "$standards_root/processed/ieee" \
  --pdf "$standards_root/$pdf"
```

`status` can exit successfully with a missing index. Check for `corpus=ready`, `extractor=fresh` and a `fresh` entry for the requested edition. Use `--pdf` to exclude unrelated PDFs. A build replaces its output corpus, so include all reviewed IEEE sources available in the shared directory when rebuilding. Use a separate output for partial builds or extractor comparisons.

```sh
scratch=$(mktemp -d) || exit 1
./bin/inet_process_standards build \
  --standards-dir "$standards_root" --output "$scratch/ieee" \
  --pdf "$standards_root/80211-2016.pdf" --pdf "$standards_root/80211-2024.pdf" \
  --pdf "$standards_root/80211be-2024.pdf" --pdf "$standards_root/802154-2024.pdf"
```

For the new build pass `--output "$scratch/ieee"` instead of the shared path below. Use `get` with an object kind and label or a canonical node ID found by `search`. Use `--document` to disambiguate labels and definitions across editions. `define` performs an exact, case-insensitive lookup.

```sh
./bin/inet_process_standards get clause 10.25.2 --document ieee80211-2024 \
  --output "$standards_root/processed/ieee" --json
```

Use `refs` for outgoing references, including unresolved or ambiguous targets. `referenced-by` lists only incoming references that resolved to the requested node. Add `--children`, `--ancestors`, or `--context <characters>` to `get` for surrounding structure. Pass the same `--output` to every lookup.

Consult the source PDF for extraction gaps, figures or layouts, ambiguous references, page verification, or a request for the original. Reuse an existing layout export in `$standards_root/processed/text` or set `first` and `last` to physical PDF page numbers and stream the range.

```sh
pdftotext -layout -f "$first" -l "$last" "$standards_root/$pdf" -
```

Cite the edition and clause, table, figure, or definition with its physical PDF page or source-span locator. Identify whether the cited material is normative or informative and flag unresolved references that affect the claim. Include the canonical node ID for corpus-derived evidence.
