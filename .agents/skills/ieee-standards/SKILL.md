---
name: ieee-standards
description: Inspect local IEEE 802.11 and IEEE 802.15.4 standards. Use for exact clauses, tables, figures, definitions, cross-references, and normative citations.
---

# IEEE standards corpus

For INET standards evidence, follow the active checkout's route for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)

Use the installed `inet_process_standards`. The `inet-skills` source repository also provides `./bin/inet_process_standards`. Resolve `<standards-root>` to the shared standards directory when available, commonly the workspace sibling `inet-standards`. Use `<standards-root>/processed/ieee` as `<corpus-output>` for the shared IEEE index and keep using that path across audits. If the workspace only provides checkout-local standards, reuse its existing corpus or build once under its ignored `standards/processed` directory.

Set `standards_root` to the PDF directory and `pdf` to the filename for the selected edition. [Reviewed documents](references/documents.md)

```sh
inet_process_standards status \
  --standards-dir "$standards_root" --output "$standards_root/processed/ieee" \
  --pdf "$standards_root/$pdf"
```

`status --pdf` checks the source PDF. An unfiltered status also lists unrelated PDFs in the shared source directory as missing. Check for `corpus=ready` and `fresh` for the requested edition. A build replaces its output corpus, so include all reviewed IEEE sources available in the shared directory when rebuilding. Use a separate output for partial builds or extractor comparisons.

```sh
inet_process_standards build \
  --standards-dir "$standards_root" --output "$standards_root/processed/ieee" \
  --pdf "$standards_root/80211-2016.pdf" --pdf "$standards_root/80211-2024.pdf" \
  --pdf "$standards_root/80211be-2024.pdf" --pdf "$standards_root/802154-2024.pdf"
```

Use `get` with an object kind and label or a canonical node ID found by `search`. Use `--document` to disambiguate labels and definitions across editions. `define` performs an exact, case-insensitive lookup.

```sh
inet_process_standards get clause 10.25.2 --document ieee80211-2024 \
  --output "$standards_root/processed/ieee" --json
```

Use `refs` for outgoing references, including unresolved or ambiguous targets. `referenced-by` lists only incoming references that resolved to the requested node. Add `--children`, `--ancestors`, or `--context <characters>` to `get` for surrounding structure. Pass the same `--output` to every lookup.

Consult the source PDF for extraction gaps, figures or layouts, ambiguous references, page verification, or a request for the original. For layout text, reuse a full export in the shared `<standards-root>/processed/text` directory when available. For individual pages, stream `pdftotext -layout -f <first-page> -l <last-page> <pdf> -` to the search or viewer. Cite the edition and clause, table, figure, or definition with its physical PDF page or source-span locator. Identify whether the cited material is normative or informative and flag unresolved references that affect the claim. Include the canonical node ID for corpus-derived evidence.
