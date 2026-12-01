# IEEE 802.11 frame interpretation

Decode the subtype before applying delivery or ACK expectations. QoS and null-data frames can have different delivery and acknowledgment semantics.

## Address fields

Interpret Address 1 using the To DS and From DS bits.

| To DS | From DS | Address 1 | Address 2 | Address 3 | Address 4 |
| ---: | ---: | --- | --- | --- | --- |
| 0 | 0 | DA/RA | SA/TA | BSSID | absent |
| 1 | 0 | BSSID/RA | SA/TA | DA | absent |
| 0 | 1 | DA/RA | BSSID/TA | SA | absent |
| 1 | 1 | RA | TA | DA | SA |

`RA` and `TA` identify the immediate wireless exchange; `DA` and `SA` identify the final MAC endpoints. AP forwarding may therefore transform the visible address layout without changing the upper-layer flow.

## Retry and fragment identity

Check sequence-space ownership in the installed model if TA, RA, TID, sequence, and fragment do not uniquely identify the exchange.

## Duration and carrier-sense evidence

Use the Duration/ID field to reconstruct the exchange reservation and NAV. Identify which decodable frame set the NAV, its expiration, and whether the duration covers the expected SIFS-separated responses. A receiver that detects energy but cannot decode the MAC header may defer physically without updating NAV.

## Distinguish failure stages

Distinguish these receiver outcomes.

* Signal not detected.
* Preamble/synchronization failure.
* PHY header or payload decoding failure.
* Bit error or FCS failure.
* Successful PHY reception followed by MAC address or state filtering.
* Duplicate removal, reordering, defragmentation, or deaggregation delay/drop.
