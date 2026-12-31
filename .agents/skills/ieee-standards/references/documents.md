# Reviewed document identities

| Source filename | Document ID | Kind |
| --- | --- | --- |
| `80211-2012.pdf` | `ieee80211-2012` | IEEE Std 802.11-2012 base standard |
| `80211-2016.pdf` | `ieee80211-2016` | IEEE Std 802.11-2016 base standard |
| `80211-2020.pdf` | `ieee80211-2020` | IEEE Std 802.11-2020 base standard |
| `80211-2024.pdf` | `ieee80211-2024` | IEEE Std 802.11-2024 base standard |
| `80211ax-2021.pdf` | `ieee80211ax-2021` | IEEE Std 802.11ax-2021 amendment |
| `80211ba-2021.pdf` | `ieee80211ba-2021` | IEEE Std 802.11ba-2021 amendment |
| `80211be-2024.pdf` | `ieee80211be-2024` | Amendment to IEEE Std 802.11-2024 |
| `80211e-2005.pdf` | `ieee80211e-2005` | IEEE Std 802.11e-2005 amendment |
| `802154-2024.pdf` | `ieee802154-2024` | IEEE Std 802.15.4-2024 base standard |

The legacy filename `80211ax-2024.pdf` is accepted for the same base document. Automatic discovery prefers `80211-2024.pdf` when both filenames exist.

## IEEE 802.11

The 802.11be-2024 amendment applies to the 2024 base standard. For Block Ack, the 2016 edition uses clause 10.24 and the 2024 edition uses 10.25. Clause 10.25 in the 2016 edition covers No Ack.

Relative `--pdf` paths resolve from the shell's working directory. Use absolute paths when selecting PDFs from the shared directory.

Consult the extraction review for known unresolved 2016 references and layout corrections. [2016 extraction review](ieee80211-2016-extraction.md)

## IEEE 802.15.4

Use `--document ieee802154-2024` on searches and structural lookups. The 2024 edition is a reference edition, not evidence that an existing model claims that edition or every PHY it defines. Older model citations require an explicit edition mapping; unavailable older texts remain a gap. Confirm the applicable PHY and MAC operating mode before deriving a check.

Representative navigation starts at clause 3.1 (definitions), clause 6 (MAC), clause 7 (MAC formats), clause 13 (O-QPSK PHY), and clause 16 (HRP UWB PHY). Verify the exact subclause and its source pages before citing a requirement.

The indexed Figure 6-2 caption locates the flowchart on physical PDF page 64. Read that page for the arrows and decisions.
