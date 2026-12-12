---
name: inet-cmdenv-log-analysis
description: Analyze INET and OMNeT++ Cmdenv logs. Use for module behavior, packet decisions, drops, errors, warnings, event numbers, simulation times, or relevant context in saved output.
---

# Analyze Cmdenv logs

Follow the active checkout's simulation diagnosis guide for reproduction and evidence. [Project guidance discovery](../../references/project-guidance-discovery.md)

Set `module` to the instantiated module path or pattern and pass these overrides as separate arguments. The prefix uses `%M` for the active context's path and can use `%m` for the module handling the event.

```sh
inet --debug -u Cmdenv -f "$ini" -c "$config" -r "$run" \
  --cmdenv-express-mode=false --cmdenv-event-banners=false \
  '--cmdenv-log-prefix=[%l] event=%e time=%t module=%M: ' \
  "--${module}.cmdenv-log-level=debug"
```

To silence other components, put the specific assignment above the wildcard in a focused INI configuration. OMNeT++ stores CLI overrides by key, so passing the catchall on the CLI can hide the specific override regardless of argument order.

```ini
<instantiated-module-path>.cmdenv-log-level = debug
**.cmdenv-log-level = off
```

Runtime log settings can only expose statements compiled into the binary. When the expected debug or trace lines are absent, verify the build mode and compiled log level.
