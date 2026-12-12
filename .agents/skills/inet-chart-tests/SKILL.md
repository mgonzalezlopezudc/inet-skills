---
name: inet-chart-tests
description: Run INET chart regression tests with opp_run_chart_tests and the media baseline repository. Use for chart selection, image differences, missing reference images, or chart CI failures. Do not use for new plots or scalar regression tests.
---

# INET chart tests

Use the checkout's gate and baseline procedures for mode, build freshness, and baseline selection. [Project guidance discovery](../../references/project-guidance-discovery.md)

## Check the runner and environment

Use the `opp_repl` and OMNeT++ Python dependencies selected by `.github/workflows/chart-tests.yml` for CI reproduction. See [command execution](../../references/command-execution.md) for environment loading.

Current `inet.opp` defaults to release mode and the `showcases` filter. Per-showcase `doc/media` links point into the `media` checkout. [Resolve the chart baseline](../../references/command-execution.md#resolve-the-pinned-baseline)

Record the `media` revision and local changes. Keep the reference revision and Python environment fixed when comparing base and feature source.

## Select and run chart tests

For a diff-based run, use the chart map with the baseline resolved for the checkout. [Test map workflow](../../references/coverage-repository.md#select-tests-for-a-change)

For a focused check, run from the INET root with an explicit `-f` analysis path filter. `--no-build` skips compilation with current binaries in the selected mode. It still runs simulations.

```sh
opp_run_chart_tests --load ./inet.opp -p inet -m release \
  -f '^showcases/wireless/errorrate(/|$)'
```

Some runner versions let the project default filter hide the implicit directory restriction. Verify the selected `.anf` files and chart count even when running from a subdirectory or passing `-w`.

Use `-i` when selecting a specific INI file. An analysis-file filter can bring in simulations from other INIs in the same directory.

Use the Python API for a chart-name filter unless the installed CLI advertises `--chart-filter`. Run the following from the INET root with a current release library and matching OMNeT++ environment.

```sh
python3 - <<'PY'
from opp_repl.simulation.workspace import get_simulation_project, load_opp_file
from opp_repl.test.chart import get_chart_test_tasks

load_opp_file("./inet.opp")
tasks = get_chart_test_tasks(
    simulation_project=get_simulation_project("inet"),
    mode="release",
    build=False,
    filter=r"^showcases/wireless/errorrate/",
    chart_filter=r"^PER vs SNIR$",
)
for task in tasks.tasks:
    print(task.analysis_file_name, task.id, task.chart_name)
PY
```

The preview still discovers simulation configurations. For execution, put the same selection arguments in a Python file and call `run_chart_tests` under `if __name__ == "__main__":`. The process scheduler can start child interpreters that need a real script path. Running the chart test from stdin can fail before exporting any images.

## Diagnose the result

Check simulation outcomes and the chart task reasons. `FAIL` includes absent references as well as image differences. `SKIP` can mean an empty `image_export_filename`.

The comparator in `opp_repl.test.chart` uses root mean square error after centering and padding to a common size, with a default threshold of zero in versions using that comparator.

Differences can leave `*-new.png` and `*-diff.png` under `media`. The runner removes matching exports and can replace prior diagnostics. Copy the diagnostics before rerunning.

For a focused diagnosis, retain the same filter and mode:

```sh
opp_run_chart_tests --load ./inet.opp -p inet -m release \
  -f '^showcases/wireless/errorrate(/|$)' \
  --no-concurrent -l INFO -L INFO --log-file chart-errorrate.log
```

For a missing reference, resolve the chart's export filename through the `doc/media` link and [check the file in the pinned baseline](../../references/command-execution.md#check-for-a-sparse-baseline-file).

To re-export an existing chart from retained results with `opp_charttool imageexport`, use the OMNeT++ Python environment with NumPy and Matplotlib. Keep the `.anf` under a directory with the project's `.project` file and preserve its relative result inputs. The tool resolves the project from the analysis file's location. Verify the requested image was produced. A chart script that omits `utils.export_image_if_needed(props)` can leave no image even when the CLI exits successfully.

## Update only approved reference images

Follow the checkout's baseline procedure. With approval, pass the same explicit selectors, mode, and simulation arguments to `opp_update_chart_test_results`. Inspect the `media` diff and rerun the same test selection. Record the analysis files, chart IDs, image paths, Python environment, and separate simulation and comparison counts.
