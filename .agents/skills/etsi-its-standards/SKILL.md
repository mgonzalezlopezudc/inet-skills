---
name: etsi-its-standards
description: Retrieve and cite ETSI ITS-G5 Release 2 requirements for radio access and media-dependent GeoNetworking. Find clauses, tables, annexes, equation page locators, and cross-references.
---

# ETSI ITS standards

| Reviewed PDF | Document ID |
| --- | --- |
| `en_303797v020101p.pdf` | `etsi-en-303797-v2.1.1` |
| `ts_1038360402v020101p.pdf` | `etsi-ts-103836-4-2-v2.1.1` |

Run the examples from the skill-suite checkout or deployment root. Set `standards_root` to the shared `inet-standards` source directory and `corpus` to a dedicated ETSI output path in a writable, ignored or temporary directory. A rebuild replaces the corpus at that path with the selected PDFs. To share an output with IEEE documents, include all desired PDFs in the same build.

```sh
./bin/inet_process_standards build --standards-dir "$standards_root" --output "$corpus" \
  --pdf "$standards_root/en_303797v020101p.pdf" \
  --pdf "$standards_root/ts_1038360402v020101p.pdf"
./bin/inet_process_standards search '"channel busy ratio"' \
  --document etsi-en-303797-v2.1.1 --output "$corpus"
./bin/inet_process_standards get clause 4.6.2 --document etsi-en-303797-v2.1.1 --output "$corpus"
./bin/inet_process_standards refs clause 6.4 --document etsi-ts-103836-4-2-v2.1.1 --output "$corpus"
```

Pass the same `--output "$corpus"` to every follow-up command. Use `get table 4`, `get clause A`, or `get equation 7` with `--document <id>`. Use `lint --document <id>` to inspect missing or ambiguous targets.

For a reference outside the corpus, use `get bibliography <label> --document <citing-document-id>`. For example, look up `i.1` in TS 103 836-4-2 to find the media-independent GeoNetworking specification. Verify the edition and cited provision in the source PDF. An undated reference can resolve to the sole indexed edition, so check the project's edition choice.

When using `status`, repeat the build's PDF selection and read the reported state even if the command exits successfully.

Use equation results as page locators. Read the PDF for formulas, table layouts, figures, and annex status before relying on them. Cite the edition, clause or object label, and physical PDF page. For INET test evidence, follow the active checkout's procedure for deriving tests from a standard. [Project guidance discovery](../../references/project-guidance-discovery.md)
