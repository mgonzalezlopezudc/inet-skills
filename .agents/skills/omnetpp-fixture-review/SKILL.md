---
name: omnetpp-fixture-review
description: Review OMNeT++ .test fixture mechanics, effective parameters and executable test oracles.
---

# Follow the executable check

Count selected files, INI runs and executed assertions separately. Resolve includes, generated files, `%extraargs`, section inheritance, assignment order and paired iteration variables. Read the included test helpers within the permitted scope. A short fixture may delegate all observation to a header.

Trace the verdict from each comparison to the harness. Check in-simulation assertions, finish callbacks, output matches, generated files and post-run commands. A shell pipeline can hide an earlier failure. For negative cases identify which run produced the expected error and match its diagnostic.

Keep side effects outside `ASSERT`. Preserve debug invariants and use an unconditional exception or external comparison for required release checks. A success marker can survive a disabled assertion, an empty loop or a missing callback. Verify the count at finish.

For timing checks correlate the trigger and response by identity. Derive the boundary independently and check adjacent ticks where applicable. Start a forbidden-output watch before the first possible emission and keep it active through the last permitted event. Use a positive control to show the input arrived and the observer was active.
