---
name: ieee-standards
description: Inspect local IEEE 802.11 and IEEE 802.15.4 standards. Use for exact clauses, tables, figures, definitions, cross-references, and normative citations.
---

# IEEE standards corpus

For INET standards evidence, follow the active checkout's route for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)

Use the installed `inet_process_standards`. When working from the `inet-skills` source repository, the tracked `./bin/inet_process_standards` provides the same interface. `<standards-root>` holds the PDFs, such as the active checkout's `standards/` or a shared standards repository. `<corpus-output>` must be writable and ignored, typically `<inet-worktree>/standards/processed`.

Select the edition and document ID before querying. [Reviewed documents](references/documents.md)

```sh
inet_process_standards status \
  --standards-dir <standards-root> --output <corpus-output>
```

`status` selects a source PDF with `--pdf`, while `lint` and retrieval select a document ID with `--document`. Check the reported corpus and document states even when `status` exits zero. If it reports `corpus=missing` or the requested document is missing from the index, build the corpus before querying. Rebuild stale, partial, or incompatible output too, and check lint diagnostics for extraction coverage. Keep generated output outside commits.

```sh
inet_process_standards build \
  --standards-dir <standards-root> --output <corpus-output>
inet_process_standards lint \
  --standards-dir <standards-root> --output <corpus-output> --json
```

Use `get clause`, `get table`, or `get figure` for known labels. Include `--document` for labels shared across editions or amendments.

```sh
inet_process_standards get clause 10.25.2 --document ieee80211-2024 \
  --standards-dir <standards-root> --output <corpus-output> --json
```

Use `define` for an exact, case-insensitive term lookup. Select a document for terms changed by an amendment.

```sh
inet_process_standards define "access point" --document ieee80211-2024 \
  --standards-dir <standards-root> --output <corpus-output> --json
```

Use `refs` for outgoing references, including unresolved or ambiguous targets. `referenced-by` returns only references that resolved to the requested canonical node. Both commands have a result limit.

```sh
inet_process_standards refs clause 10.25.2 --document ieee80211-2024 \
  --standards-dir <standards-root> --output <corpus-output> --json
inet_process_standards referenced-by clause 10.25.3 --document ieee80211-2024 \
  --standards-dir <standards-root> --output <corpus-output> --json
```

Use `search` to discover canonical node IDs accepted by `get`. Add `--children`, `--ancestors`, or `--context <characters>` to `get` when the surrounding structure matters.

```sh
inet_process_standards search "<clause, table, field, or distinctive phrase>" \
  --standards-dir <standards-root> --output <corpus-output> --json
inet_process_standards get <canonical-node-id> \
  --standards-dir <standards-root> --output <corpus-output> --json
```

Consult the source PDF for extraction gaps, figures or layouts, ambiguous references, page verification, or a request for the original. Cite the edition and clause, table, figure, or definition with its physical PDF page or source-span locator. Identify whether the cited material is normative or informative and flag unresolved references that affect the claim. Include the canonical node ID for corpus-derived evidence.
