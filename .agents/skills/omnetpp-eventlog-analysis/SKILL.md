---
name: omnetpp-eventlog-analysis
description: Reconstruct OMNeT++ message and event causality from event logs when Cmdenv logs and packet captures are insufficient. Use for event scheduling, message transmission, delivery, cancellation, timer behavior, self-messages, or event order.
---

# Analyze OMNeT++ event logs

Follow the checkout's simulation diagnosis guide. Set `event_log` to a distinct output path for the run and `intervals` to the simulation-time window covering the cause and symptom. [Project guidance discovery](../../references/project-guidance-discovery.md)

```sh
inet --debug -u Cmdenv -f "$ini" -c "$config" -r "$run" \
  --record-eventlog=true --eventlog-file="$event_log" \
  --eventlog-recording-intervals="$intervals"
```

Use interval syntax such as `9.9..10.1`. Omitting either bound opens that end. Omit the option for full-run recording. Decode entries using the running OMNeT++ version's event-log format.

Follow the event number and message ID from scheduling or send through delivery, cancellation, or deletion. Use tree or encapsulation IDs and module paths when the trace crosses copies or wrappers. Correlate Cmdenv by event/time and PCAP by timestamp and packet fields.
