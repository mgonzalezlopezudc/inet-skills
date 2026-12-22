---
name: inet-simulation-run
description: Run INET simulations with the INET launcher (`inet`) and Cmdenv or Qtenv. Use for normal execution, short diagnostic runs, initialization failures, runtime errors, or interactive graphical debugging.
---

# Run INET simulations

When the shared `omnetpp-run-checks` skill is available, use it for the common checks. Apply the INET instructions below within the requested scope.

Run from the configuration's working directory in the intended INET environment. [Command execution](../../references/command-execution.md) · [Project guidance discovery](../../references/project-guidance-discovery.md)

Put the launcher mode first. `inet -m debug` can send `debug` to OMNeT++ as an INI filename.

```sh
inet --debug -u Cmdenv -f omnetpp.ini -c "$config" -r "$run"
```

[Inspect launcher arguments](../../references/command-execution.md#inspect-launcher-arguments) before invoking the runner directly. For a debugger, use the launcher form in `inet-lldb-debugging`.
