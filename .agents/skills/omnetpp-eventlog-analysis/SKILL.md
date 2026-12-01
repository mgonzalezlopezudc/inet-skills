---
name: omnetpp-eventlog-analysis
description: Reconstruct OMNeT++ message and event causality from event logs when Cmdenv logs and packet captures are insufficient. Use for event scheduling, message transmission, delivery, cancellation, timer behavior, self-messages, or event order.
---

# Analyze OMNeT++ event logs

Use the active checkout's simulation diagnosis guide. Add an event log when simulator scheduling or message movement is the missing evidence. [Project guidance discovery](../../references/project-guidance-discovery.md)

```sh
--record-eventlog=true
--eventlog-file="logs/<config>-<run>.elog"
```

To limit recording cost, use `--eventlog-recording-intervals=9.9..10.1` with intervals covering the cause as well as the symptom. Omitting either bound opens that end of the interval. Use the event log format of the running OMNeT++ version when decoding entries.

Follow the event number and message ID from scheduling or send through delivery, cancellation, or deletion. Use tree or encapsulation IDs and module paths when the trace crosses copies or wrappers. Correlate Cmdenv by event/time and PCAP by timestamp and packet fields.
