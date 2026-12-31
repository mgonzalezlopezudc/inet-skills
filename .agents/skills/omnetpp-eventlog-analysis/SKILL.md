---
name: omnetpp-eventlog-analysis
description: Records OMNeT++ event logs for a run or time window and traces event order, message delivery and timer causality.
---

# Analyze OMNeT++ event logs

Start from the original command, including the launcher, build mode, working directory, INI files, configuration, run number and overrides. Capture into a fresh directory so the original results remain available. For example, in Bash set `mode` to the original `release` or `debug` and `overrides` to an array of the original scenario options. Replace any previous output or event-log settings.

Choose a window covering the cause and symptom, such as `intervals=9.9..10.1` in seconds. For a full capture omit the recording option and check for inherited restrictions. OMNeT++ 6.5 treats an explicit `..` or `0..` recording interval as the end of the interval list.

```bash
root=$(git rev-parse --show-toplevel) || exit 1
scratch="$root/out"
mkdir -p "$scratch" || exit 1
results=$(mktemp -d "$scratch/eventlog.XXXXXXXX") || exit 1
event_log="$results/trace.elog"
"$launcher" "--${mode:?set the original build mode}" -u Cmdenv -f "$ini" -c "$config" -r "$run" \
  "${overrides[@]}" --result-dir="$results" \
  --record-eventlog=true --eventlog-file="$event_log" --config-recording=all \
  --eventlog-recording-intervals="$intervals" || exit 1
```

Set `stop` from the successful run's actual termination message in seconds, `scalars` to its single-run text `.sca` file and `skill_dir` to this skill's directory. Run [the window check](scripts/check_window.py) with one pair of bounds in seconds at a time. Use `window=9.9..10.1` for the example above or `window=..` to check the whole run.

```bash
python3 "$skill_dir/scripts/check_window.py" "$event_log" --scalars "$scalars" \
  --interval "$window" --stop "$stop"
```

The helper compares run IDs and the configured intervals. Without `--scalars` it only summarizes events. Check for manual recording changes, module filters or a truncated log before inferring coverage. Report the stop time, event count and first and last event numbers and times. Event #0 records initialization and can appear even when the interval lies outside the run.

A missing file, an incomplete interval or zero matching events cannot establish silence. To confirm a quiet interval, widen the capture to include known events on either side, verify the same observer recorded them and check the original interval again.

Check that the symptom still occurs. Use full-run scalars to verify totals across the entire run. If another build is needed for additional diagnostics, report it as a separate comparison.

Decode entries using the running OMNeT++ version's event-log format. Follow the event number and message ID from scheduling or send through delivery, cancellation, or deletion. Use tree or encapsulation IDs and module paths when the trace crosses copies or wrappers. Correlate Cmdenv by event/time and PCAP by timestamp and packet fields.
