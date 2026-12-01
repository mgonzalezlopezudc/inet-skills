---
name: inet-cmdenv-log-analysis
description: Analyze INET and OMNeT++ Cmdenv logs. Use for module behavior, packet decisions, drops, errors, warnings, event numbers, simulation times, or relevant context in saved output.
---

# Analyze Cmdenv logs

Follow the active checkout's simulation diagnosis guide for reproduction and evidence. [Project guidance discovery](../../references/project-guidance-discovery.md)

Use these Cmdenv overrides to record log level, event number, simulation time, and the active context component's full path. `%m` gives the event module's full path when it differs from the active context.

```sh
--cmdenv-express-mode=false
--cmdenv-event-banners=false
'--cmdenv-log-prefix=[%l] event=%e time=%t module=%M: '
'--<instantiated-module-path>.cmdenv-log-level=debug'
```

To silence other components, put the specific assignment above the wildcard in a focused INI configuration. OMNeT++ stores CLI overrides by key, so passing the catchall on the CLI can hide the specific override regardless of argument order.

```ini
<instantiated-module-path>.cmdenv-log-level = debug
**.cmdenv-log-level = off
```

Runtime log settings can only expose statements compiled into the binary. When the expected debug or trace lines are absent, verify the build mode and compiled log level.
