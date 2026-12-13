---
name: inet-lldb-debugging
description: Debug INET and OMNeT++ simulations at C++ source level with LLDB when logs, captures, event logs, or results are insufficient. Use for runtime errors, crashes, aborts, segfaults, unresolved hangs, breakpoints, watchpoints, or local-variable inspection. Use Cmdenv by default. Use Qtenv only when interactive visualization is also necessary.
---

# Debug INET with LLDB

Follow the active checkout's simulation diagnosis guide. [Project guidance discovery](../../references/project-guidance-discovery.md)

From the scenario directory, launch through INET so it passes the debug executable, library, NED folders, and exclusions directly to LLDB. [Command execution](../../references/command-execution.md)

```sh
TOOL='lldb --' inet --debug -u Cmdenv -f "$ini" -c "$config" -r "$run" \
  --debug-on-errors=true
```

`--debug-on-errors=true` traps at the reported error. For an automated backtrace, set `TOOL='lldb -b -o run -o bt --'`. If invoking LLDB directly, reconstruct the argument list from `inet --debug --printcmd`. The printed command leaves semicolon-separated exclusions unquoted, so copy the value as one argument.

Inspect stored fields with `frame variable` before expressions that call simulator methods. Use `inet-packet-tag-debugging` for packet internals. The `wifi` profile adds the MAC and PHY breakpoint reference in `inet-80211-packet-debugging`.
