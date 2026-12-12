---
name: inet-simulation-run
description: Run INET simulations with the INET launcher (`inet`) and Cmdenv or Qtenv. Use for normal execution, short diagnostic runs, initialization failures, runtime errors, or interactive graphical debugging.
---

# Run INET simulations

Run from the configuration's working directory in the intended INET environment. [Command execution](../../references/command-execution.md) · [Project guidance discovery](../../references/project-guidance-discovery.md)

Put the launcher mode first. `inet -m debug` can send `debug` to OMNeT++ as an INI filename.

```sh
inet --debug -u Cmdenv -f omnetpp.ini -c "$config" -r "$run"
```

Use `inet --debug --printcmd` to inspect the resolved arguments. Its output can contain an unquoted semicolon-separated `-x` value. Pass that list as one argument to a direct invocation. For a debugger, use the launcher form in `inet-lldb-debugging`.
