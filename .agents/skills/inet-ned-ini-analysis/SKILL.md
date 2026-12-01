---
name: inet-ned-ini-analysis
description: Analyze INET NED and omnetpp.ini configuration behavior before simulation execution or diagnosis. Use for module types, inheritance, wildcard precedence, parameter overrides, effective module paths, or typename selection. Also use for radio/medium compatibility, recorder paths, and configuration defects.
---

# Analyze NED and INI configuration

Use the active checkout's NED rules and simulation diagnosis guide. [Project guidance discovery](../../references/project-guidance-discovery.md)

Resolve the network and selected run's `extends` chain, then trace the NED type, inherited submodule, `typename`, and parameter declaration. For eligible parameter assignments, OMNeT++ takes the first matching INI pattern in the effective order. A more specific wildcard does not outrank a preceding match. Check for fixed NED assignments and CLI overrides too.

Check representation compatibility for radio/medium pairs and use instantiated module paths for INI patterns. `PcapRecorder.moduleNamePatterns` is an exception that selects sibling modules by names such as `wlan[0]`. Use a short Cmdenv initialization when the instantiated type or value remains ambiguous.
