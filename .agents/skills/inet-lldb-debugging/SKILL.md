---
name: inet-lldb-debugging
description: Debug INET and OMNeT++ simulations at C++ source level with LLDB when logs, captures, event logs, or results are insufficient. Use for runtime errors, crashes, aborts, segfaults, unresolved hangs, breakpoints, watchpoints, or local-variable inspection. Use Cmdenv by default. Use Qtenv only when interactive visualization is also necessary.
---

# Debug INET with LLDB

Follow the active checkout's simulation diagnosis guide. [Project guidance discovery](../../references/project-guidance-discovery.md)

Resolve the complete command with `inet --debug --printcmd` followed by the reproduction arguments. Use the resolved `opp_run_dbg` with debug model libraries, or the resolved standalone `INET_dbg`. Put the simulator command after LLDB's `--`. Quote each printed NED or exclusion list as one argument even when the launcher prints embedded semicolons without quotes. [Command execution](../../references/command-execution.md)

```sh
lldb -- opp_run_dbg <resolved NED/library arguments> \
  -u Cmdenv -f <ini> -c <config> -r <run> --debug-on-errors=true
```

`--debug-on-errors=true` traps at the reported error. For an automated backtrace or a failed interactive transport handshake, use `lldb -b -o run -o bt -- ...`.

Inspect stored fields with `frame variable` before expressions that call simulator methods. For lifetime bugs, trace the object address through ownership transfer or deletion. A watchpoint on a pointer variable only catches changes to that variable. Use `inet-packet-tag-debugging` for packet internals and the breakpoint reference in `inet-80211-packet-debugging` for MAC and PHY decisions.

Use Qtenv when the investigation needs graphical state or event stepping.
