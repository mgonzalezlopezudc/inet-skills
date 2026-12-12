---
name: inet-ned-ini-analysis
description: Analyze INET NED and omnetpp.ini configuration behavior before simulation execution or diagnosis. Use for module types, inheritance, wildcard precedence, parameter overrides, effective module paths, or typename selection. Also use for radio/medium compatibility, recorder paths, and configuration defects.
---

# Analyze NED and INI configuration

Use the active checkout's NED rules and simulation diagnosis guide. [Project guidance discovery](../../references/project-guidance-discovery.md)

From the scenario directory, inspect the section order and expanded INI entries for one selected run. Use the same INI files, launcher mode, and overrides as the reproduction.

```sh
inet --debug -u Cmdenv -f "$ini" -c "$config" -q sectioninheritance
inet --debug -u Cmdenv -f "$ini" -c "$config" -r "$run" -q runconfig
```

`-q runconfig` expands iteration variables before network construction. To verify an instantiated NED type, initialize the network and inspect the `t` field of its module-created (`MC`) event-log entry. Eligible parameter assignments use the first matching INI pattern in effective order, even when a later match is more specific. Check fixed NED assignments and CLI overrides as well.

An INI `.typename` value is a string after iteration-variable substitution. A conditional written directly there can reach NED lookup as a literal such as `0 == 1 ? "ChoiceB" : "ChoiceA"`. Use literal names in separate configurations, a NED type expression, or a parallel iteration variable for a sweep:

```ini
description = "${variant=0,1}"
*.selected.typename = ${choice="ChoiceA","ChoiceB" ! variant}
```

For a missing literal type, check the selected feature profile, NED roots and exclusions, and the required `like` interface before changing the assignment. For radio failures check the analog representations of the radio and medium. INI patterns use instantiated module paths. `PcapRecorder.moduleNamePatterns` selects sibling module names such as `wlan[0]`.
