---
name: janus-standards
description: Verify JANUS underwater acoustic signalling, packet formats, channel access and application fields against the local NATO ANEP-87 Edition A Version 2 PDF.
---

# JANUS standards

For linked worktrees run the examples from the installed `standards-tools` checkout with absolute archive and output paths. Find its `bin` directory with `dirname "$(realpath "$(command -v inet_process_standards)")"`. For a self-contained package use its root. Build refreshed indexes only in a fresh scratch directory and keep the shared indexes read-only during lookup.

Use the February 2024 publication for Edition A Version 2. The letter on PDF page 3 identifies changes from Version 1. Check Annex E before applying historical values. The publication edition and the packet version field are separate.

Use Bash. Override the defaults for a different archive or dedicated JANUS index.

```bash
standards_root=${standards_root:-"$PWD/../ardora-standards"}
corpus=${corpus:-"$standards_root/processed/janus"}
sources=(--standards-dir "$standards_root" --output "$corpus"
  --pdf "$standards_root/ANEP-87 EDA V2 E.pdf")
./bin/inet_process_standards status "${sources[@]}"
```

Reuse a ready corpus with a fresh extractor and all 108 pages fresh. The profile checks the SHA-256 digest of the reviewed English PDF. A source mismatch requires checking the replacement PDF, even if its cover and page count match. A generated file checksum mismatch can be repaired by an ordinary build.

Queries, including `lint`, verify the generated files before returning results. To create or refresh the index, run `scratch=$(mktemp -d) && ./bin/inet_process_standards build --standards-dir "$standards_root" --output "$scratch/index" "${sources[@]:4}"` in the same shell. Set `corpus="$scratch/index"` for subsequent lookups after a successful build.

```bash
target=(--document anep-87-a-v2 --output "$corpus")
./bin/inet_process_standards get clause 2.1.11 "${target[@]}"
./bin/inet_process_standards get table III "${target[@]}"
./bin/inet_process_standards get clause D.002.08 --children --json "${target[@]}"
```

| Question | Lookup |
| --- | --- |
| Baseline fields, wake-up tones, cargo, bands | 2.1.1, 2.1.5, 2.1.10, 2.1.11 |
| Carrier sensing, backoff, telephone coexistence | 2.2.1–2.2.3 |
| User classes, reservation intervals, repeat intervals | Annexes A, B, C |
| Application fields | Follow immediate children from D to the class and then the application |

Annex D keys preserve printed digits. For example, `D.002.08` locates “002 – 08” on PDF page 64. Cite the printed class and application. A class assignment in Annex A alone does not specify a payload.

The index separates raised footnote markers with brackets. Annex B ends at index `127 [4]` on PDF page 37. Table I’s version and scheduling notes appear under 2.1.1 even though the PDF prints them below 2.1.2. Check mathematical superscripts in the PDF.

Annex C index 10 on PDF page 39 prints 33 seconds and 0.004 days. The formula gives 33 seconds, approximately 0.0004 days. Use the seconds column for timing and report the discrepancy when citing the conversion.

Table and figure lookups locate captions. Inspect the preceding rows or image in the PDF, including earlier pages for long tables. The enclosing clause includes extracted rows. Cite NATO ANEP-87, edition, printed label and physical PDF page.

Paragraph citations link to their enclosing clause. Read 2.1.7.2 and 2.1.7.3 as paragraphs 2 and 3 of 2.1.7, and 2.2.3-2 as paragraph 2 of 2.2.3. A partial index needs both PDF pages 22 and 23 to resolve 2.1.7.2. Use the complete 108-page PDF as input even for partial builds.
