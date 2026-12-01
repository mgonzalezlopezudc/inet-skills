---
name: inet-80211-regression-testing
description: Add IEEE 802.11 invariants, standards requirements, HE/EHT feature gates, and frame-exchange evidence to an INET regression design. Use with inet-regression-testing for Wi-Fi MAC/PHY, management, retries, aggregation, Block Ack, association, or negotiated capabilities. Do not use for protocol-neutral regression design alone.
---

# IEEE 802.11 regression testing

Use with `inet-regression-testing`.

Use [project-guidance-discovery.md](../../references/project-guidance-discovery.md) to discover the active checkout's current WLAN guidance. For a normative claim, use `ieee80211-standards` to identify the applicable standard revision, clause, role, and negotiated conditions. Define the expected exchange from that evidence. Distinguish normative behavior from an intentional documented model limitation.

## WLAN invariant selection

Choose the smallest protocol-visible invariant that establishes the claim:

- management state and the corresponding request/response or timeout path;
- transmitter sequence/retry state and the expected ACK, Block Ack, retry, or drop outcome;
- QoS/TID mapping, aggregation window progress, reorder state, or fragment state;
- protection and channel-access decisions, including the relevant virtual/physical carrier sense;
- receiver power, SNIR, interference, synchronization, or error decision at the intended radio;
- AP forwarding address roles and duplicate-suppression identity;
- the negotiated HT/VHT/HE/EHT capability and operation elements that enable the mechanism.

For HE/EHT behavior, trace the effective NED/INI request through the active gate, any required advertisement or negotiation, and the production frame decision. Use `inet-ned-ini-analysis` to resolve configuration precedence or activation.

## Frame-exchange evidence

A production MAC assertion can establish transmitted frame content. A peer delivery claim needs evidence at the receiver. Use a PCAP for exchange details the assertions leave open and record the capture point, time window, configuration, run, and seed. PCAP can omit failed or corrupted receptions. Use `inet-80211-packet-debugging` for the corresponding MAC or PHY decisions.
