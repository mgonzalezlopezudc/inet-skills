---
name: inet-build-debug-modes
description: Build INET debug artifacts, generated code, and model libraries. Diagnose stale objects, generated message code, opp_makemake or make failures, library names, and custom libraries. Use before tests or LLDB when release/debug components do not match.
---

# INET debug builds

Use the checkout's build and test requirements to choose the mode. For debug builds, these components must agree. See [project guidance discovery](../../references/project-guidance-discovery.md) and [command execution](../../references/command-execution.md).

- build: `make MODE=debug -j$(nproc)`;
- launcher: `inet --debug`;
- runner and INET library: `opp_run_dbg` and `src/libINET_dbg.so`;
- custom project libraries: their debug variants.

Use `inet --debug --printcmd` to inspect launcher resolution. Use the resulting runner and library arguments for a direct LLDB invocation.

For an additional model library, pass its stem to `-l` so OMNeT++ adds the platform prefix, mode suffix, and extension. For example, `inet --debug -l ./PassiveScanAudit ...` resolves `./libPassiveScanAudit_dbg.so` on Linux. A stem such as `./libPassiveScanAudit_dbg` duplicates the prefix and debug suffix. If the invocation requires an exact file, pass its path including the extension.

Test-local compilation does not rebuild `libINET_dbg.so`. If execution still reflects old code after an INET build, check generated MSG artifacts, custom libraries, and the linked and loaded library paths.

When LLDB cannot resolve source, locals, or breakpoints, inspect debug symbols, optimization, loaded images, and source/binary revision:

```text
(lldb) image list
(lldb) image lookup --name '<symbol>'
```
