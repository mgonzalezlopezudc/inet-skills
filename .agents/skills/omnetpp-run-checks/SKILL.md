---
name: omnetpp-run-checks
description: Check OMNeT++ launch configuration, run identity, diagnostic traces and comparison inputs before interpreting simulation results.
---

Record simulator and model versions, build mode, loaded library paths, configuration, run number, seeds and effective time limit. Give each run a fresh result directory.

Before comparing runs check termination reason, measurement window, warmup and recording flags. Match scalar run IDs with the requested configuration and repetition. Treat a missing recording differently from a recorded zero. Account for failed and missing runs before pooling results.

## Establish the effective run

Use the project's launcher in the scenario directory. Supply the same INI, configuration, run number and overrides used for the failing run. Ask for `-q sectioninheritance` to see fallback sections, then `-q runconfig` with the selected run to inspect expansion. Check the instantiated NED type and the first matching assignment before changing a wildcard.

For debugging, match the executable, model libraries and build mode. Confirm the loaded image path in LLDB before interpreting a pending breakpoint. For a separate opp_repl checkout, source its environment and compare `command -v opp_repl` with `python3 -c 'import opp_repl; print(opp_repl.__file__)'`. Record missing runners as unexecuted checks.

## Compare traces

For Cmdenv enable `--cmdenv-express-mode=false` and use `'--cmdenv-log-prefix=[%l] event=%e time=%t module=%M: '`. Put the specific module log level above its catchall in the INI file. Correlate by event number and simulation time. For packet captures use separate files for each observation point, count records with `capinfos -c` and inspect the link type before applying TShark display filters. Missing capture records alone cannot identify a model drop.

## Compare replications

Define the metric, denominator, horizon and exclusions first. Check scalar identities and sample counts before comparing intervals or updating baselines. For a paired design vary only the selected factor and verify matching offered inputs and stream assignments. Compute one metric per run and one difference per independent pair. Matching seed numbers alone cannot establish that the models consumed the same workload.
