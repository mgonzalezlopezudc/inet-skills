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

Test-local compilation does not rebuild `libINET_dbg.so`. If the library exists but the loader reports a missing dependency such as `libtracicpp.so`, inspect its dependencies with `ldd "$inet_library"` on Linux. Load the dependency environment used for that feature build before retrying.

For a feature-specific build, run `opp_featuretool list` or `opp_featuretool isenabled "$feature_id"` from the INET root. Inspect generated makefile inputs with `opp_featuretool options -f` for folder exclusions and `-l` for linker options. Check `.nedexclusions` for runtime NED exclusions. The tool has no `status` or `validate` commands. For NED syntax validation, use `opp_nedtool validate "$ned_file"`.
