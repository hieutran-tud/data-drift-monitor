# Data Drift Monitor

Data Drift Monitor compares a reference CSV with a current CSV and reports changes that can invalidate assumptions in a data or machine-learning pipeline.

It uses Population Stability Index (PSI) for numeric columns, Total Variation Distance (TVD) for categorical columns, and an explicit missingness check. Every result includes the underlying score, status, and summary statistics so an alert can be investigated rather than merely acknowledged.

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

python -m data_drift \
  examples/reference.csv \
  examples/current.csv \
  --columns plan,monthly_spend
```

The console script `data-drift` is equivalent when the Python scripts directory is on `PATH`.

## Pipeline usage

```bash
data-drift data/reference.csv data/current.csv \
  --columns plan,monthly_spend \
  --format markdown --output drift-report.md \
  --fail-on drift
```

The command returns exit code `1` when schema changes or drift at the selected threshold is detected. Use `--fail-on watch` for a stricter gate.

## Thresholds

| Score | Status | Interpretation |
| ---: | --- | --- |
| `< 0.10` | stable | Little evidence of distribution change |
| `< 0.25` | watch | Investigate the change and its cause |
| `>= 0.25` | drift | Treat as a pipeline or model-risk signal |

The thresholds are practical defaults, not universal truth. They should be calibrated to the feature, sample size, and operational cost of false alarms.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

## Limitations and roadmap

This version reads CSV files in memory and uses equal-width numeric bins based on the reference range. A production extension could add streaming histograms, Parquet adapters, confidence intervals, and a scheduled monitor that stores historical reports.
