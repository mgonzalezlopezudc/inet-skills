---
name: etsi-its-standards
description: Retrieve and cite ETSI ITS-G5 Release 2 requirements for radio access and media-dependent GeoNetworking. Find clauses, tables, annexes, equation page locators, and cross-references.
---

# ETSI ITS standards

[Locate the standards processor](../../references/command-execution.md#run-the-standards-processor) before running the examples.

| Reviewed PDF | Document ID |
| --- | --- |
| `en_303797v020101p.pdf` | `etsi-en-303797-v2.1.1` |
| `ts_1038360402v020101p.pdf` | `etsi-ts-103836-4-2-v2.1.1` |

Use Bash. Set `standards_root` to the PDF directory and `corpus` to the dedicated ETSI index, usually `"$standards_root/processed/etsi"`. Check it before building.

```bash
sources=(--standards-dir "$standards_root" --output "$corpus"
  --pdf "$standards_root/en_303797v020101p.pdf"
  --pdf "$standards_root/ts_1038360402v020101p.pdf")
./bin/process-standards status "${sources[@]}"
```

Reuse the index when it reports `corpus=ready`, `extractor=fresh` and both documents are `fresh`. When the index needs rebuilding and both PDFs are available, run `scratch=$(mktemp -d) && ./bin/process-standards build --standards-dir "$standards_root" --output "$scratch/index" "${sources[@]:4}"` in the same shell. Set `corpus="$scratch/index"` for subsequent lookups after a successful build.

```sh
./bin/process-standards search 'channel busy ratio' \
  --document etsi-en-303797-v2.1.1 --output "$corpus"
./bin/process-standards get clause 4.6.2 --document etsi-en-303797-v2.1.1 --output "$corpus"
```

Pass the same `--output "$corpus"` to each lookup. Search requires all word tokens and ranks an exact title more highly. Extra quotes inside the search string do not enforce phrase matching. Use `get` with the document ID for a known label.

Use `get bibliography` with the citing document ID for a reference outside the index. In TS 103 836-4-2, `i.1` identifies the media-independent GeoNetworking specification. An undated reference can resolve to the sole indexed edition, so check the project's edition choice.

Use equation results as page locators. Read the PDF for formulas, table layouts, figures, and annex status before relying on them. Cite the edition, clause or object label, and physical PDF page. For INET test evidence, follow the active checkout's procedure for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)
