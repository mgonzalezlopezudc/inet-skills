## Contents

* Select the capture point
* Add a recorder with command-line overrides
* Select the recorded representation
* Bound capture cost
* Validate the artifact

## Select the capture point

Check whether the instantiated node exposes `numPcapRecorders`. `moduleNamePatterns` selects sibling module names such as `eth[0]`, `wlan[*]`, or `ppp[0]`. A `.` selects the recorder's parent.

Ingress/egress meaning depends on the packet signal observed at that module. Inspect the recorder subscription or module source when direction is not explicit in the capture.

## Add a recorder with command-line overrides

Append scoped overrides to the run command. This example uses a Bash array `INET_RUN` for the base command.

```sh
NODE='*.host[0]'
PCAP="logs/${CONFIG}-${RUN}-host0-eth0.pcapng"

"${INET_RUN[@]}" \
  -c "$CONFIG" \
  -r "$RUN" \
  "--${NODE}.numPcapRecorders=1" \
  "--${NODE}.pcapRecorder[0].pcapFile=\"$PCAP\"" \
  "--${NODE}.pcapRecorder[0].fileFormat=\"pcapng\"" \
  "--${NODE}.pcapRecorder[0].timePrecision=9" \
  "--${NODE}.pcapRecorder[0].moduleNamePatterns=\"eth[0]\"" \
  "--${NODE}.pcapRecorder[0].alwaysFlush=true" \
  "--${NODE}.pcapRecorder[0].verbose=false" \
  '--**.checksumMode="computed"' \
  '--**.fcsMode="computed"'
```

Use `alwaysFlush=true` when an abort could leave buffered frames unwritten.

Use the string value `"computed"` for the effective checksum and FCS parameters the selected representation needs. Declared values can fail byte serialization. The C++ names `CHECKSUM_COMPUTED` and `FCS_COMPUTED` are unavailable as NED string values.

## Select the recorded representation

`moduleNamePatterns` selects where packets are observed. `dumpProtocols` selects which protocol representation is written. For example:

```sh
"--${NODE}.pcapRecorder[0].dumpProtocols=\"ipv4 ipv6\""
```

For native Wi-Fi, use `ieee80211mac` when provided by the model. If link-type detection fails, check packet protocol tags, `dumpProtocols`, and the recorder's link-type conversion helpers.

## Bound capture cost

Use `packetFilter` with INET expression syntax at recording time. Apply Wireshark display filters with TShark after recording. `snaplen` limits the bytes available to the dissector.

## Validate the artifact

Before reasoning from the capture, confirm that it is nonempty and decodes at the intended link layer:

```sh
capinfos -c "$PCAP"
tshark -n -r "$PCAP" -c 10
```
