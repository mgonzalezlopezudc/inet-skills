---
name: omnetpp-result-plotting
description: Create reproducible, non-interactive plots from OMNeT++ .sca and .vec results with the native Python result-analysis API. Use for scalar, vector, statistic, or histogram plots and comparisons across configurations or repetitions. Derive confidence intervals, empirical cumulative distribution functions (ECDFs), or summaries with time weighting. Save reproducible scripts and figures.
---

# Plot OMNeT++ results

Use the active checkout's result analysis guide to select the observational unit, reduction, and comparison. [Project guidance discovery](../../references/project-guidance-discovery.md)

Load `.sca` and `.vec` files with `omnetpp.scave.results` in the configured OMNeT++ environment. Use the bundled inventory script to see recorded result types, names, units, and metadata columns.

```sh
python <skill-dir>/scripts/inspect_results.py \
  <run.sca> <run.vec> --filter '<result filter>'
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

Use `get_vectors`, `get_statistics`, or `get_histograms` for those items. `include_config_entries=True` adds configuration metadata when iteration variables or run attributes are insufficient. The API converts values to base units by default. To time-weight a state vector, retrieve the sample at or before the window start before clipping. [Analysis patterns](references/analysis-patterns.md)

For a direct vector plot:

```sh
python <skill-dir>/scripts/plot_vector.py <run.vec> \
  --filter '<filter>' --kind step --ylabel '<label [unit]>' --output <figure.png>
```

Save the analysis script and figure with the filters, selected runs, units, and window needed to reproduce the plot.
