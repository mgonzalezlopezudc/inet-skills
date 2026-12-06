---
name: flexray-standards
description: Retrieve clauses, figures, tables, and references from local FlexRay Consortium v3.0.1 protocol, electrical physical layer, and protocol conformance PDFs.
---

# FlexRay standards

| Reviewed PDF | Document ID | Use |
| --- | --- | --- |
| `flexray-protocol-3.0.1.pdf` | `flexray-protocol-3.0.1` | PS10 protocol requirements |
| `flexray-epl-3.0.1.pdf` | `flexray-epl-3.0.1` | EPL10 electrical physical layer requirements |
| `flexray-protocol-conformance-3.0.1.pdf` | `flexray-protocol-conformance-3.0.1` | PCTS10 test stimuli and expected observations |

Building a corpus requires Poppler's `pdfinfo` and `pdftotext` and FTS5 support in Python's SQLite library. Set `standards_root` to the PDF directory, such as the shared `inet-standards` folder. Choose a dedicated `corpus` path in a writable ignored or temporary directory. A rebuild replaces the corpus with the selected PDFs. Run the tracked `./bin/inet_process_standards` from the skills checkout or deployment root, or use the installed `inet_process_standards` command.

```sh
./bin/inet_process_standards build --standards-dir "$standards_root" --output "$corpus" \
  --pdf "$standards_root/flexray-protocol-3.0.1.pdf" \
  --pdf "$standards_root/flexray-epl-3.0.1.pdf" \
  --pdf "$standards_root/flexray-protocol-conformance-3.0.1.pdf"
./bin/inet_process_standards search 'active star wakeup' --document flexray-epl-3.0.1 --output "$corpus"
./bin/inet_process_standards get clause 9.3.6 --children --json --document flexray-epl-3.0.1 --output "$corpus"
./bin/inet_process_standards get figure 5-16 --document flexray-protocol-3.0.1 --output "$corpus"
./bin/inet_process_standards get clause B.4.29 --document flexray-protocol-3.0.1 --output "$corpus"
./bin/inet_process_standards get clause 2.7.5 --document flexray-protocol-conformance-3.0.1 --output "$corpus"
./bin/inet_process_standards get table 2 --document flexray-protocol-conformance-3.0.1 --output "$corpus"
./bin/inet_process_standards refs clause 2.1 --document flexray-protocol-conformance-3.0.1 --output "$corpus"
./bin/inet_process_standards get bibliography EPL10 --document flexray-protocol-3.0.1 --output "$corpus"
```

Run `status` with the same `--standards-dir`, `--output` and `--pdf` options as `build`. Confirm `corpus=ready` and `fresh` for each selected document regardless of the exit status. Rebuild if those states indicate an incomplete or stale corpus. Use the same `--output` for all lookups. For an unresolved citation to an indexed document, read the source qualifier and look up the target with `get` and its own `--document` value. EPLAN10 and PLCT10 are companion documents outside these profiles.

`get --children --json` lists immediate children. Follow nested clauses to locate their figures and tables, then open the PDF for their contents. For a PCTS10 panel such as Figure 17a, look up the numbered caption (Figure 17) and inspect the panel on that PDF page. `lint --output "$corpus"` reports detected citation and extraction issues. An intervening caption can end a clause's indexed text and reference list. Read the PDF through the next section heading before deriving a requirement. Cite the document, edition, exact label and physical PDF page. For INET evidence, use the active checkout's procedure for deriving protocol tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)
