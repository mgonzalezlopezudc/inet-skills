---
name: inet-80211-packet-debugging
description: Debug IEEE 802.11 PHY and MAC frame exchanges in OMNeT++/INET from reproducible evidence. Use for generation, channel access, transmission, reception, ACK/RTS/CTS/Block Ack, aggregation, or retransmission. Also use for association, roaming, AP forwarding, PHY interference, rate control, or drops. Evidence can include captures, logs, results, source inspection, or LLDB.
---

# Debug IEEE 802.11 frame exchanges

Follow the active checkout's simulation diagnosis and WLAN routes. [Project guidance discovery](../../references/project-guidance-discovery.md)

Find the first divergent transition:

```text
upper packet → management/data service → queue/QoS → DCF/EDCA
→ frame exchange → PHY construction → radio medium/channel
→ receiver decision → recipient MAC → upper delivery
```

Resolve the instantiated AP/station, management, MAC, radio, and radio-medium types. Check that the disputed feature is implemented, enabled, and negotiated where applicable. Use `ieee80211-standards` for normative requirements and `inet-pcap-tshark-analysis` to configure the recorder and computed checksum/FCS modes.

Correlate the sender and receiver by TA, RA, TID, sequence, and fragment. Check the Retry bit, ACK policy, timing, and aggregation as relevant. For a missing response, verify whether the recipient rejected DATA, skipped or failed to transmit the response, or transmitted a response the originator failed to decode. A MAC trace omits PHY attempts that never reached that observation point.

## References

- [scope-and-reproducibility.md](references/scope-and-reproducibility.md): instantiated types, feature gates, and comparisons.
- [frame-model.md](references/frame-model.md): frame fields, addresses, sequence/fragment state, NAV, FCS, and errors.
- [phy-carrier-sense-and-timing.md](references/phy-carrier-sense-and-timing.md): radio compatibility, thresholds, interference, decoding, carrier sense, and timing.
- [mac-retry-aggregation-and-rate-control.md](references/mac-retry-aggregation-and-rate-control.md): coordination, protection, ACK/retry, fragmentation, aggregation, Block Ack, and rates.
- [management-forwarding-and-feature-gates.md](references/management-forwarding-and-feature-gates.md): association, roaming, AP forwarding, power save, and HT/VHT/HE/EHT gates.
- [evidence-tools.md](references/evidence-tools.md): 802.11 capture fields and source searches.
- [lldb-80211-breakpoints.md](references/lldb-80211-breakpoints.md): Wi-Fi breakpoint targets.
- [scenario-playbooks.md](references/scenario-playbooks.md): common failure investigations.
