---
name: etsi-its-standards
description: Retrieve and cite ETSI ITS Release 2 requirements for ITS-G5 radio access, media-dependent GeoNetworking and VRU Awareness Messages (VAM). Find clauses, tables, annexes, equation page locators, and cross-references.
---

# ETSI ITS standards

[Locate the standards processor](../../references/command-execution.md#run-the-standards-processor) before running the examples.

| Reviewed PDF | Document ID |
| --- | --- |
| `en_303797v020101p.pdf` | `etsi-en-303797-v2.1.1` |
| `ts_10330003v020401p.pdf` | `etsi-ts-103300-3-v2.4.1` |
| `ts_1038360402v020101p.pdf` | `etsi-ts-103836-4-2-v2.1.1` |

Use Bash. Set `standards_root` to the project archive and `corpus` to the dedicated ETSI index, usually `"$standards_root/processed/etsi"`. Check it before building.

```bash
etsi_dir="$standards_root/source/etsi"
[ -d "$etsi_dir" ] || etsi_dir="$standards_root"  # Legacy flat archive
sources=(--standards-dir "$standards_root" --output "$corpus"
  --pdf "$etsi_dir/en_303797v020101p.pdf"
  --pdf "$etsi_dir/ts_10330003v020401p.pdf"
  --pdf "$etsi_dir/ts_1038360402v020101p.pdf")
./bin/process-standards status "${sources[@]}"
```

Reuse the index when it reports `corpus=ready`, `extractor=fresh` and the required documents are `fresh`. For a subset, omit unused PDFs from the array. To rebuild with the selected PDFs, run `scratch=$(mktemp -d) && ./bin/process-standards build --standards-dir "$standards_root" --output "$scratch/index" "${sources[@]:4}"` in the same shell. Set `corpus="$scratch/index"` for subsequent lookups after a successful build.

```sh
./bin/process-standards search 'channel busy ratio' \
  --document etsi-en-303797-v2.1.1 --output "$corpus"
./bin/process-standards get clause 4.6.2 --document etsi-en-303797-v2.1.1 --output "$corpus"
./bin/process-standards get clause 7.4.2 --document etsi-ts-103300-3-v2.4.1 --output "$corpus"
```

Pass the same `--output "$corpus"` to each lookup. Search requires all word tokens and ranks an exact title more highly. Extra quotes inside the search string do not enforce phrase matching. Use `get` with the document ID for a known label.

The full `processed/etsi` index includes ASN.1 modules and 5G specifications. To rebuild the full collection, point `--standards-dir` at `source/etsi` and omit the PDF selection.

Use `get bibliography` with the citing document ID for a reference outside the index. In TS 103 836-4-2, `i.1` identifies the media-independent GeoNetworking specification. An undated reference can resolve to the sole indexed edition, so check the project's edition choice.

Use equation results as page locators. Read the PDF for formulas, table layouts, figures, and annex status before relying on them. Cite the edition, clause or object label, and physical PDF page. For INET test evidence, follow the active checkout's procedure for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)
