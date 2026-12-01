# Management, forwarding, and feature gates

## Scanning and association

Read the management-model description in `doc/src/users-guide/ch-80211.rst`, then resolve the instantiated management type before choosing which scanning, authentication, association, or roaming transitions to trace.

For infrastructure setup, trace state and frames through:

```text
scan → candidate selection → authentication → association → data eligibility
```

For a missing Beacon or Probe exchange, distinguish frame generation, channel/dwell timing, PHY reception, BSSID/SSID filtering, candidate recording, and scan timeout. For association, inspect request capabilities, response status, AP station-table insertion, STA state transition, and any immediate deauthentication/disassociation.

Do not infer WPA/RSN or key exchange from the presence of 802.11 Authentication frames unless the model implements it.

For roaming, measure the last usable old-AP frame, trigger, scan dwell, candidate selection, authentication/reassociation, new AP forwarding update, and first usable data. Separate RF outage, scan latency, management latency, distribution-system convergence, network-layer state, and transport recovery.

## AP forwarding

An infrastructure AP is both an 802.11 peer and a distribution-system forwarding point. Trace wireless and wired observations separately:

```text
uplink:   STA --To DS--> AP wireless → decapsulation/bridge → wired destination
downlink: source → AP bridge → 802.11 construction --From DS--> STA
```

Inspect association state, address transformation, BSSID and DS bits, interface tags, bridge/learning state, output queue, wired capture, VLAN/filtering policy, and ARP/ND or routing when relevant. Wireless-to-wireless traffic through one AP normally produces two over-the-air exchanges rather than a direct STA-to-STA frame.

## Broadcast and multicast

Group-addressed traffic normally has no ordinary ACK or MAC retry and often uses a basic/robust rate. Check AP replication, group addressing, forwarding, power-save buffering, and recipient filtering. Do not compare group reliability directly with acknowledged unicast or diagnose the expected lack of ACK as failure.

## Power save

Apply power-save expectations only after confirming implementation. Track radio sleep/wake, AP knowledge, buffering, TIM/DTIM or trigger indication, buffered release, More Data state, and return to sleep. A radio state change alone does not prove AP buffering, U-APSD, TWT, or another complete protocol mechanism.

## Modern feature gate

After confirming the mode is implemented and active, check which protocol mechanisms the model represents.

* Spatial-stream counts can model rates without beamforming or channel matrices.
* OFDMA and multi-user behavior require resource and per-user signaling beyond concurrent ordinary frames.
* EHT multi-link operation requires explicit link identity and coordination between radios.
* A 60 GHz mode can use omnidirectional antennas without directional training.
* OCB permits communication outside infrastructure association.

Report which abstraction affects the observed mechanism.
