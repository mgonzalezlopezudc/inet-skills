---
name: omnetpp-eventlog-analysis
description: Records OMNeT++ event logs for a run or time window and traces event order, message delivery and timer causality.
---

# Analyze OMNeT++ event logs

Start from the original command, including the launcher, build mode, working directory, INI files, configuration, run number and overrides. Capture into a fresh directory so the original results remain available. For example, in Bash set `mode` to the original `release` or `debug` and `overrides` to an array of the original scenario options. Replace any previous output or event-log settings.

Choose a window covering the cause and symptom, such as `intervals=9.9..10.1` in seconds. Omitting either bound opens that end. For full-run recording omit the interval option from both commands.

```bash
results=$(mktemp -d) || exit 1
event_log="$results/trace.elog"
"$launcher" "--${mode:?set the original build mode}" -u Cmdenv -f "$ini" -c "$config" -r "$run" \
  "${overrides[@]}" --result-dir="$results" \
  --record-eventlog=true --eventlog-file="$event_log" \
  --eventlog-recording-intervals="$intervals" || exit 1
```

Set `stop` from the successful run's actual termination message in seconds and `skill_dir` to the directory containing this skill. Run [the window check](scripts/check_window.py) once per interval, passing one pair of bounds at a time.

```bash
python3 "$skill_dir/scripts/check_window.py" "$event_log" --interval "$intervals" --stop "$stop"
```

Report whether the run covered the interval, the event count and the first and last event numbers and times. Event #0 records initialization and can appear even when the requested interval lies outside the run. A missing file, an incomplete interval or zero matching events cannot establish silence. To confirm a quiet interval, widen the capture to include known events on either side, verify the same observer recorded them and check the original interval again.

Check that the symptom still occurs. Use full-run scalars to verify totals across the entire run. If another build is needed for additional diagnostics, report it as a separate comparison.

Decode entries using the running OMNeT++ version's event-log format. Follow the event number and message ID from scheduling or send through delivery, cancellation, or deletion. Use tree or encapsulation IDs and module paths when the trace crosses copies or wrappers. Correlate Cmdenv by event/time and PCAP by timestamp and packet fields.
