# Reviewed document identities

| Source filename | Document ID | Kind |
| --- | --- | --- |
| `80211-2016.pdf` | `ieee80211-2016` | IEEE Std 802.11-2016 base standard |
| `80211-2024.pdf` | `ieee80211-2024` | IEEE Std 802.11-2024 base standard |
| `80211be-2024.pdf` | `ieee80211be-2024` | Amendment to IEEE Std 802.11-2024 |
| `802154-2024.pdf` | `ieee802154-2024` | IEEE Std 802.15.4-2024 base standard |

The processor ingests only reviewed profiles, not every PDF in the directory. A ready corpus does not imply an unregistered PDF was indexed. Check the requested document in `status`.

The legacy filename `80211ax-2024.pdf` is accepted for the same base document. Automatic discovery prefers `80211-2024.pdf` when both filenames exist.

## IEEE 802.11

The 802.11be-2024 amendment applies to the 2024 base standard. For Block Ack, the 2016 edition uses clause 10.24 and the 2024 edition uses 10.25. Clause 10.25 in the 2016 edition covers No Ack.

The build command replaces the corpus at its output path. Omit `--pdf` to include all reviewed PDFs present in the source directory. Use a separate output directory for a build that selects only one PDF. Relative `--pdf` paths start at the current directory, not at `--standards-dir`.

Select the edition by ID.

```sh
inet_process_standards get clause 10.24.2 --document ieee80211-2016 --output <corpus-output> --json
inet_process_standards define "access point (AP)" --document ieee80211-2016 --output <corpus-output> --json
```

Consult the extraction review for known unresolved 2016 references and layout corrections. [2016 extraction review](ieee80211-2016-extraction.md)

## IEEE 802.15.4

Use `--document ieee802154-2024` on searches and structural lookups. The 2024 edition is a reference edition, not evidence that an existing model claims that edition or every PHY it defines. Older model citations require an explicit edition mapping; unavailable older texts remain a gap. Confirm the applicable PHY and MAC operating mode before deriving a check.

Representative navigation starts at clause 3.1 (definitions), clause 6 (MAC), clause 7 (MAC formats), clause 13 (O-QPSK PHY), and clause 16 (HRP UWB PHY). Verify the exact subclause and its source pages before citing a requirement.

```sh
inet_process_standards get figure 6-2 --document ieee802154-2024 --output <corpus-output> --json
```

Figure 6-2's extracted node locates its caption on physical PDF page 64. Inspect that PDF page for the flowchart arrows and decisions; the caption alone is not the algorithm.
