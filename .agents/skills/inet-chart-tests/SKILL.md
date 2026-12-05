---
name: inet-chart-tests
description: Run INET chart regression tests with opp_run_chart_tests and the media baseline repository. Use for chart selection, image differences, missing reference images, or chart CI failures. Do not use for new plots or scalar regression tests.
---

# INET chart tests

Use the checkout's gate and baseline procedures for mode, freshness, and baseline selection. The chart runner executes simulations for selected `.anf` files, exports PNGs through `omnetpp.scave`, and compares those images against references. See [project guidance discovery](../../references/project-guidance-discovery.md).

## Check the runner and environment

Use the `opp_repl` and OMNeT++ Python dependencies selected by `.github/workflows/chart-tests.yml` for CI reproduction. See [command execution](../../references/command-execution.md) for environment loading.

Current `inet.opp` defaults to release mode and the `showcases` filter. It looks up images via per-showcase links from `doc/media` into the `media` checkout. Check those links when references are absent. To resolve the baseline for the source commit in a worktree prepared for that checkout, use the baseline command from the active workflow:

```sh
opp_checkout_test_baselines --load . -p inet chart
```

Record the `media` revision and local changes. Keep the reference revision and Python environment fixed when comparing base and feature source.

## Select and run chart tests

For a diff-based run, use the chart map with the baseline resolved for the checkout. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

For a focused check, run from the INET root with an explicit `-f` analysis path filter. `--no-build` skips compilation with current binaries in the selected mode. It still runs simulations.

```sh
opp_run_chart_tests --load . -p inet -m release \
  -f '^showcases/wireless/errorrate(/|$)'
```

Some runner versions let the project default filter hide the implicit directory restriction. Verify the selected `.anf` files and chart count even when running from a subdirectory or passing `-w`.

Use `-i` when selecting a specific INI file. An analysis-file filter can bring in simulations from other INIs in the same directory.

For a chart-name filter, check whether the installed CLI lists `--chart-filter`. If it rejects that option, check the signature of `opp_repl.test.chart.run_chart_tests`. In versions that supply the Python `chart_filter` argument, load the checkout's `.opp` file with `load_opp_file(".")` and select the project with `get_simulation_project("inet")` from `opp_repl.simulation.workspace`. For example, pass that project as `simulation_project` with `mode="release"`, `filter=r"^showcases/wireless/errorrate/"` and `chart_filter=r"^PER vs SNIR$"`. Use `get_chart_test_tasks` with the same filters to inspect the chart IDs and names before execution.

## Diagnose the result

Check simulation outcomes and the chart task reasons. `FAIL` includes absent references as well as image differences. `SKIP` can mean an empty `image_export_filename`.

The comparator in `opp_repl.test.chart` uses root mean square error after centering and padding to a common size, with a default threshold of zero in versions using that comparator.

Differences can leave `*-new.png` and `*-diff.png` under `media`. The runner removes matching exports and can replace prior diagnostics. Copy the diagnostics before rerunning.

For a focused diagnosis, retain the same filter and mode:

```sh
opp_run_chart_tests --load . -p inet -m release \
  -f '^showcases/wireless/errorrate(/|$)' \
  --no-concurrent -l INFO -L INFO --log-file chart-errorrate.log
```

Distinguish changes in chart input results from changes in fonts, layout, or export dependencies. For a missing reference, check the `media` revision, chart export filename, and directory links.

## Update only approved reference images

Follow the checkout's baseline procedure. With approval, pass the same explicit selectors, mode, and simulation arguments to `opp_update_chart_test_results`. Inspect the `media` diff and rerun the same test selection. Record the analysis files, chart IDs, image paths, Python environment, and separate simulation and comparison counts.
