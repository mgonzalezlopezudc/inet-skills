## Select the capture point

Check whether the instantiated node exposes `numPcapRecorders`. `moduleNamePatterns` selects sibling module names such as `eth[0]`, `wlan[*]`, or `ppp[0]`. A `.` selects the recorder's parent.

Ingress/egress meaning depends on the packet signal observed at that module. Inspect the recorder subscription or module source when direction is not explicit in the capture.

## Add a recorder with command-line overrides

Set `ini`, `CONFIG` and `RUN` to the INI file, configuration and run number. This example adds recorder 0 to a node with no active recorder. On a node that already records, reuse an existing recorder or add an index and set `numPcapRecorders` to include it.

```sh
NODE='*.host[0]'
PCAP="logs/${CONFIG}-${RUN}-host0-eth0.pcapng"

inet --debug -u Cmdenv -f "$ini" -c "$CONFIG" -r "$RUN" \
  "--${NODE}.numPcapRecorders=1" \
  "--${NODE}.pcapRecorder[0].pcapFile=\"$PCAP\"" \
  "--${NODE}.pcapRecorder[0].fileFormat=\"pcapng\"" \
  "--${NODE}.pcapRecorder[0].timePrecision=9" \
  "--${NODE}.pcapRecorder[0].moduleNamePatterns=\"eth[0]\"" \
  '--**.checksumMode="computed"' \
  '--**.fcsMode="computed"'
```

Add `"--${NODE}.pcapRecorder[0].alwaysFlush=true"` for diagnostics that may abort before buffered frames are written.

Use the string value `"computed"` for the effective checksum and FCS parameters the selected representation needs. Declared values can fail byte serialization. The C++ names `CHECKSUM_COMPUTED` and `FCS_COMPUTED` are unavailable as NED string values.

## Select the recorded representation

`dumpProtocols` selects the recorded representation:

```sh
"--${NODE}.pcapRecorder[0].dumpProtocols=\"ipv4 ipv6\""
```

For native Wi-Fi, use `ieee80211mac` when provided by the model. If link-type detection fails, check packet protocol tags, `dumpProtocols`, and the recorder's link-type conversion helpers.

## Bound capture cost

Use `packetFilter` with INET expression syntax at recording time. Apply Wireshark display filters with TShark after recording. `snaplen` limits the bytes available to the dissector.
