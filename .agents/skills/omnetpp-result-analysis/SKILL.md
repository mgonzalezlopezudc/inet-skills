---
name: omnetpp-result-analysis
description: Analyze OMNeT++ scalar and vector results with opp_scavetool (export -F CSV-R or CSV-S). Use after a simulation produces .sca or .vec files. Also use for searches, comparisons, or extraction of recorded simulation statistics.
---

# Analyze OMNeT++ results

Use the active checkout's result analysis guide for comparisons and its simulation diagnosis guide for causal claims. [Project guidance discovery](../../references/project-guidance-discovery.md)

Select `.sca` and `.vec` inputs by run metadata. Check the filter against the recorded run, module, item name, type, and units before export.

```sh
opp_scavetool query -l -T s \
  -f 'module =~ "**.host[0].app[0]" AND name =~ "packetsReceived:count"' input.sca
opp_scavetool export -f '<filter>' -F CSV-R -o <output.csv> <inputs>
```

Use `query -l` for item filters on `module` and `name`. `query -r` selects runs and rejects item fields. Use `-T s` for scalars or `-T v` for vectors, and write filters with infix operators such as `=~` and `AND`. The filter language has no `type(vector)` function.

Use `-F CSV-R` for result records with metadata rows or `-F CSV-S` for spreadsheet-oriented output, including vectors. `-F CSV` is invalid.

Record match counts and the vector interval. Treat an absent recording as missing data. Correlate vector timestamps with logs or captures when an aggregate leaves the causal transition unresolved.
