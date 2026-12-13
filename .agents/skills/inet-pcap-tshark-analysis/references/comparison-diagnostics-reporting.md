## Compare observation points

Use protocol identifiers and `frame.time_epoch` to correlate files. `frame.number` belongs to one capture, and recently forwarded frames can have changed Ethernet headers or packet lengths. Use an end-to-end ID or a stable payload/sequence when tracing across encapsulation or forwarding.

## Account for duplicate observations

One logical packet may appear several times because recorders observe transmission and reception signals, multiple interfaces, encapsulation boundaries, forwarding, multicast copies, or retransmissions. Distinguish observations using the capture point, direction metadata, headers, sequence identifiers, length, and simulation time.

## Diagnose empty or undecoded captures

For a zero-packet capture, check the following.

1. Check that the node instantiates the recorder and `moduleNamePatterns` matches an interface that carries the traffic.
2. Check observed signals, `dumpProtocols`, `packetFilter`, time interval, and any link-type conversion.
3. Use targeted recorder logs if subscription or serialization is still unclear.

For undecoded frames, compare the selected dump protocol with the file's encapsulation. Decode a representative frame with `-V -x`.

## Build automated assertions

Use a decoded field export and test its match count. Keep the display filter and capture point in the failure message. A zero count means only that no matching decoded frame exists in that capture.

Set `FILTER` to the display filter and `FILTERED` to a new output path. Preserve the original and validate the derived file before using it as evidence.

```sh
tshark -n -r "$PCAP" -Y "${FILTER:?}" -w "${FILTERED:?}" &&
  capinfos -c "$FILTERED"
```

## Walkthrough Tables for IEEE 802.11 Examples

The optional `walkthrough` profile provides `inet-80211-walkthrough-writer` for publishing tables. It requires the active checkout to track both `examples/ieee80211/analysis/wifi_analysis.py` and its sibling `README.md`. If the skill or analyzer is unavailable, report the gap and keep TShark output diagnostic.
