---
name: omnetpp-result-plotting
description: Create reproducible, non-interactive plots from OMNeT++ .sca and .vec results with the native Python result-analysis API. Use for scalar, vector, statistic, or histogram plots and comparisons across configurations or repetitions. Derive confidence intervals, empirical cumulative distribution functions (ECDFs), or summaries with time weighting. Save reproducible scripts and figures.
---

# Plot OMNeT++ results

Use the active checkout's result analysis guide to select the observational unit, reduction, and comparison. [Project guidance discovery](../../references/project-guidance-discovery.md)

In the matching OMNeT++ Python environment, set `skill_dir` to this skill's directory and `result_file` to a recorded scalar or vector file. The inventory lists vector metadata without materializing sample arrays.

```sh
python3 "$skill_dir/scripts/inspect_results.py" "$result_file"
```

```python
from omnetpp.scave import results

results.set_inputs(input_files)
frame = results.get_scalars(
    filter_expression,
    include_attrs=True,
    include_runattrs=True,
    include_itervars=True,
)
```

Use `get_vectors`, `get_statistics`, or `get_histograms` for those items. `include_config_entries=True` adds configuration metadata. Use the returned `unit` column for axis labels. The API can convert recorded units to base units. [Vector windows and time weighting](references/analysis-patterns.md)

For a vector file, set `vector_filter` to an expression for one vector in one run and `figure` to the output path. The default vertical label uses the returned name and unit. If overriding it with `--ylabel`, preserve the converted unit.

```sh
python3 "$skill_dir/scripts/plot_vector.py" "$result_file" \
  --filter "$vector_filter" --kind step --output "$figure"
```

For a bounded state plot, pass both `--start-time` and `--end-time` in seconds with `--kind step`. Choose an observed interval where the state remains defined. The plot carries in the last state at or before the start and holds the last state to the end. With a one-sided bound, the helper selects recorded samples.
