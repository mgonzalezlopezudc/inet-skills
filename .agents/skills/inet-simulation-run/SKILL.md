---
name: inet-simulation-run
description: Run INET simulations with the INET launcher (`inet`) and Cmdenv or Qtenv. Use for normal execution, short diagnostic runs, initialization failures, runtime errors, or interactive graphical debugging.
---

# Run INET simulations

Use the active checkout's simulation diagnosis guide and build mode. [Project guidance discovery](../../references/project-guidance-discovery.md)

Run `inet` from the configuration's working directory. When setup is needed, initialize OMNeT++ and the intended INET worktree in the same shell. [Command execution](../../references/command-execution.md)

Use Cmdenv for automated runs and Qtenv for interactive inspection. Put the launcher mode first, as in `inet --debug`. `inet -m debug` can send `debug` to OMNeT++ as an INI filename.

```sh
inet --debug -u Cmdenv -f omnetpp.ini -c <config> -r <run>
inet --debug -u Qtenv -f omnetpp.ini -c <config> -r <run>
```

Use `inet --debug --printcmd` with the run arguments to inspect the resolved executable, libraries, NED path, and exclusions. Supply custom NED roots and libraries when the scenario needs them. Quote a semicolon-separated NED path as one argument. Use `inet-lldb-debugging` when `--debug-on-errors=true` needs a debugger to catch the trap.
