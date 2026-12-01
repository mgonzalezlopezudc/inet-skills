# Analysis patterns

## Confidence intervals across runs

Reduce to one row per condition and independent run before computing a t interval. When the run identifier is `runID`, check that constraint on the source of the summary.

```python
import numpy as np
import pandas as pd
from scipy.stats import t

def summarize_ci95(
    per_run: pd.DataFrame,
    condition_columns: list[str],
) -> pd.DataFrame:
    if per_run.duplicated([*condition_columns, "runID"]).any():
        raise ValueError("More than one value per condition and run")
    summary = (
        per_run.groupby(condition_columns, dropna=False)["value"]
        .agg(mean="mean", std="std", count="count")
        .reset_index()
    )
    summary["se"] = summary["std"] / np.sqrt(summary["count"])
    summary["ci95"] = np.where(
        summary["count"] > 1,
        t.ppf(0.975, summary["count"] - 1) * summary["se"],
        np.nan,
    )
    return summary
```

The interval is undefined for a single measured run.

## Reduce vectors per run

`get_vectors` supplies paired `vectime` and `vecvalue` arrays. For an event-weighted reduction after warm-up, use a mask on `vectime` to select the corresponding values.

```python
records = []
for _, row in vectors.iterrows():
    times = np.asarray(row["vectime"], dtype=float)
    values = np.asarray(row["vecvalue"], dtype=float)
    selected = values[times >= warmup]
    if selected.size:
        record = row.drop(labels=["vectime", "vecvalue"]).to_dict()
        record["value"] = float(selected.mean())
        record["sample_count"] = int(selected.size)
        records.append(record)
per_run = pd.DataFrame.from_records(records)
```

Perform any module aggregation selected by the canonical analysis definition before calling the across-run summary.

## Time-weighted mean

For a piecewise-constant signal, load the state sample at or before `start` and the changes through the window. Keep timestamps in recorded order. `searchsorted(..., side="right")` takes the last recorded state if several changes share a timestamp.

```python
def time_weighted_mean(times, values, start, end):
    times = np.asarray(times, dtype=float)
    values = np.asarray(values, dtype=float)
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

## ECDF and pooled samples

State whether the ECDF weights each event or each run equally. Pooling raw samples gives longer or busier runs more influence.

## Rate from a cumulative counter

```python
delta_time = np.diff(times)
delta_value = np.diff(counter_values)
valid = (delta_time > 0) & (delta_value >= 0)
rate = scale * delta_value[valid] / delta_time[valid]
rate_times = times[1:][valid]
```

Choose `scale` from the recorded counter unit, for example `8` for bytes to bits. Report counter resets instead of silently treating them as valid intervals.

## Large vectors

Use the native API's time bounds when the analysis does not need the sample before the window.

```python
vectors = results.get_vectors(
    filter_expression,
    start_time=start_time,
    end_time=end_time,
    **query_options,
)
```

Downsample after computing statistics. Preserve state transitions for step plots or narrow the displayed window.
