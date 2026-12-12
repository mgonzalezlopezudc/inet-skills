# Analysis patterns

## Read vector windows

`get_vectors` returns paired `vectime` and `vecvalue` arrays per row. Its time bounds are in seconds and select `[start_time, end_time)`. For event samples, pass both bounds to the reader. A state may persist across the entire window without producing a sample inside it. For state reductions, leave the lower query bound unset and retain the last sample at or before the analysis start.

## Time-weighted mean

For a piecewise-constant signal, choose an interval within the observed run. After setting the input files, load the history needed for the left edge:

```python
vectors = results.get_vectors(filter_expression, include_attrs=True, end_time=end)
```

Keep timestamps in recorded order. `searchsorted(..., side="right")` takes the last recorded state when several changes share a timestamp. Convert values to at least one dimension because base-unit conversion can return a zero-dimensional array for a single sample.

```python
import numpy as np

def time_weighted_mean(times, values, start, end):
    times = np.atleast_1d(np.asarray(times, dtype=float))
    values = np.atleast_1d(np.asarray(values, dtype=float))
    if len(times) != len(values) or end <= start:
        raise ValueError("Invalid vector or interval")
    if np.any(np.diff(times) < 0):
        raise ValueError("Vector times are out of order")

    boundaries = np.concatenate(
        ([start], times[(times > start) & (times < end)], [end])
    )
    interval_starts = boundaries[:-1]
    indices = np.searchsorted(times, interval_starts, side="right") - 1
    if np.any(indices < 0):
        raise ValueError("No recorded value at the interval start")

    durations = np.diff(boundaries)
    return float(np.average(values[indices], weights=durations))
```
