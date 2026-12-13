## Validate and scope the capture

```sh
tshark -n -q -r "$PCAP" -z io,phs
```

If `capinfos` reads the capture but TShark reports a path permission error, try a single-pass decode through standard input with `tshark -n -r - -c 10 < "$PCAP"`. For two-pass analysis use a readable, seekable copy.

Use `-Y` for offline display filters and `-V -x` for selected full decodes. When combined with `-Y`, `-c` caps input packets read, including packets filtered out. [TShark manual](https://www.wireshark.org/docs/man-pages/tshark.html)

## Export a packet timeline

Set `FILTER` to a display filter such as `tcp` or `wlan`. Include fields that identify the packet and observation point.

```sh
tshark \
  -n \
  -r "$PCAP" \
  -Y "$FILTER" \
  -T fields \
  -E header=y \
  -E separator=, \
  -E quote=d \
  -E occurrence=f \
  -e frame.number \
  -e frame.time_epoch \
  -e frame.interface_id \
  -e frame.interface_name \
  -e eth.src \
  -e eth.dst \
  -e ip.src \
  -e ip.dst \
  -e ipv6.src \
  -e ipv6.dst \
  -e tcp.srcport \
  -e tcp.dstport \
  -e udp.srcport \
  -e udp.dstport \
  -e _ws.col.Protocol \
  -e _ws.col.Info
```

An empty field can indicate that the captured representation lacks the protocol layer.

## Correlate with simulation evidence

INET records simulation time as the packet timestamp. Correlate `frame.time_epoch` with `%t` in Cmdenv logs. `frame.time_relative` is relative to the capture and is unsuitable for direct simulation-time correlation.

For TCP sequences across captures, use `tcp.seq_raw` and `tcp.ack_raw` or explicitly disable relative sequence numbers. `tcp.stream` is also capture-local.

When the exact timestamp formatting differs, search a small surrounding interval in the Cmdenv log; the decision that caused a transmission may precede the captured packet.

## Analyze TCP exchanges

First list conversations and the stream numbers present in this capture.

```sh
tshark -n -q -r "$PCAP" -z conv,tcp
tshark -n -r "$PCAP" -Y 'tcp' -T fields -e tcp.stream \
  -e ip.src -e ipv6.src -e tcp.srcport -e ip.dst -e ipv6.dst -e tcp.dstport
```

Set `STREAM` to the number of the relevant stream. If the list is empty, check the capture point and decoding before continuing.

```sh
tshark -n -r "$PCAP" -Y "tcp.stream == ${STREAM:?}"
```

For retransmission diagnosis, export timestamps, endpoints, raw sequence/ACK numbers, `tcp.len`, flags, and the relevant `tcp.analysis.*` fields. Attribute `tcp.analysis.*` to the dissector's heuristics.

Use stream following only when payload reconstruction matters:

```sh
tshark -n -q -r "$PCAP" -z "follow,tcp,ascii,${STREAM:?}"
```

## Diagnose missing fields

Find exact field names before adding unfamiliar `-e` arguments. One unrecognized name aborts the export. Generated display columns such as `_ws.col.Info` can work even when absent from the registration table. Set `field_prefix` to the protocol prefix or field stem.

```sh
tshark -G fields | awk -F '\t' -v prefix="$field_prefix" '$1 == "F" && index($3, prefix) == 1 {print $3}'
```

If frames decode only as `Data` or expected fields are absent:

1. Inspect the capture encapsulation and protocol hierarchy.
2. Decode one frame with `-V -x`.
3. Check the recorder's `dumpProtocols`, capture module, and link type.
4. Determine whether the capture starts at Ethernet, raw IP, IEEE 802.11, PPP, or another representation.
5. Use recorder logs or simulator evidence when no Wireshark dissector represents the needed INET data.
