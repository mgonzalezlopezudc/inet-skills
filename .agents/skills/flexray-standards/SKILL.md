---
name: flexray-standards
description: Retrieve clauses, figures, tables, and references from local FlexRay Consortium v3.0.1 protocol, electrical physical layer, and protocol conformance PDFs.
---

# FlexRay standards

For linked worktrees run the examples from the installed `standards-tools` checkout with absolute archive and output paths. Find its `bin` directory with `dirname "$(realpath "$(command -v inet_process_standards)")"`. For a self-contained package use its root. Build refreshed indexes only in a fresh scratch directory and keep the shared indexes read-only during lookup.

| Reviewed PDF | Document ID | Use |
| --- | --- | --- |
| `flexray-protocol-3.0.1.pdf` | `flexray-protocol-3.0.1` | PS10 protocol requirements |
| `flexray-epl-3.0.1.pdf` | `flexray-epl-3.0.1` | EPL10 electrical physical layer requirements |
| `flexray-protocol-conformance-3.0.1.pdf` | `flexray-protocol-conformance-3.0.1` | PCTS10 test stimuli and expected observations |

Set `standards_root` to the PDF directory and `corpus` to a dedicated FlexRay index. Use Bash.

```bash
sources=(--standards-dir "$standards_root" --output "$corpus"
  --pdf "$standards_root/flexray-protocol-3.0.1.pdf"
  --pdf "$standards_root/flexray-epl-3.0.1.pdf"
  --pdf "$standards_root/flexray-protocol-conformance-3.0.1.pdf")
./bin/inet_process_standards status "${sources[@]}"
```

Reuse the index when it reports `corpus=ready`, `extractor=fresh` and all three documents are `fresh`. When the index needs rebuilding and all PDFs are available, run `scratch=$(mktemp -d) && ./bin/inet_process_standards build --standards-dir "$standards_root" --output "$scratch/index" "${sources[@]:4}"` in the same shell. Set `corpus="$scratch/index"` for subsequent lookups after a successful build.

```sh
./bin/inet_process_standards get clause 9.3.6 --children --json --document flexray-epl-3.0.1 --output "$corpus"
./bin/inet_process_standards get bibliography EPL10 --document flexray-protocol-3.0.1 --output "$corpus"
```

For an unresolved citation to an indexed document, look up the target using its own `--document` value. EPLAN10 and PLCT10 are companion documents outside these profiles.

`get --children --json` lists immediate children. Follow nested clauses to locate their figures and tables, then open the PDF for their contents. For a PCTS10 panel such as Figure 17a, look up the numbered caption (Figure 17) and inspect the panel on that PDF page. `lint --output "$corpus"` reports detected citation and extraction issues. An intervening caption can end a clause's indexed text and reference list. Read the PDF through the next section heading before deriving a requirement. Cite the document, edition, exact label and physical PDF page. For INET evidence, use the active checkout's procedure for deriving protocol tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)
