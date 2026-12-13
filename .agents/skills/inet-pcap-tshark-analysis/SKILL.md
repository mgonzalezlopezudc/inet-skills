---
name: inet-pcap-tshark-analysis
description: Analyze INET packet exchanges with PcapRecorder, Cmdenv, TShark, and capinfos. Use for capture setup, packet searches, protocol headers, TCP streams, retransmissions, or comparison across nodes and interfaces. Check whether an exchange occurred. Correlate captured packets with Cmdenv logs when necessary.
---

# Analyze INET packet captures

Choose observation points using the active checkout's simulation diagnosis guide. [Project guidance discovery](../../references/project-guidance-discovery.md)

`moduleNamePatterns` selects where `PcapRecorder` observes packets. `dumpProtocols` selects their recorded representation. Start with computed checksum/FCS modes for fields serialized into the capture. These modes affect packet processing, so keep them effective for both sides of any measured comparison or retain a separate original-mode reproduction.

Use separate files for observation points. Set `PCAP` to the capture path. Check packet counts with `capinfos -c "$PCAP"` and decode the first ten frames with `tshark -n -r "$PCAP" -c 10`. An empty PCAPng file can still have a header and nonzero size.

## References

- [capture-setup.md](references/capture-setup.md): recorder setup and capture-point selection.
- [tshark-inspection.md](references/tshark-inspection.md): fields, timelines, TCP analysis, and correlation.
- [comparison-diagnostics-reporting.md](references/comparison-diagnostics-reporting.md): multi-point comparison and empty/undecoded captures.
