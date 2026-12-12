---
name: omnetpp-result-analysis
description: Analyze OMNeT++ scalar and vector results with opp_scavetool (export -F CSV-R or CSV-S). Use after a simulation produces .sca or .vec files. Also use for searches, comparisons, or extraction of recorded simulation statistics.
---

# Analyze OMNeT++ results

Use the active checkout's result analysis guide for comparisons and its simulation diagnosis guide for causal claims. [Project guidance discovery](../../references/project-guidance-discovery.md)

Set `input` and `output` to the result file and CSV path. Preview the same filter before exporting. A zero-match export can exit successfully with no result rows.

```sh
filter='type =~ scalar AND module =~ "**.host[0].app[0]" AND name =~ "packetsReceived:count"'
opp_scavetool query -l -f "$filter" "$input"
opp_scavetool export -f "$filter" -F CSV-R -o "$output" "$input"
```

Use `query -l` for item filters on `module` and `name`. `query -r` selects runs and rejects item fields. Result match expressions use glob-like patterns, including `**` across module path segments and `[0..3]` for indices. Use `type =~ vector` to filter vectors.

Use `-F CSV-R` for result records with metadata rows or `-F CSV-S` for spreadsheet-oriented output. CSV-R stores each vector's samples in the `vectime` and `vecvalue` cells and retains the recorded units. For vector exports, `--start-time` is inclusive and `--end-time` exclusive. These bounds select samples, so omit the lower bound when the analysis needs the preceding state.
