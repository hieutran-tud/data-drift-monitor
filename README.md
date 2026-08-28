# Data Drift Monitor

[![CI](https://github.com/hieutran-tud/data-drift-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/hieutran-tud/data-drift-monitor/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Data Drift Monitor compares a reference CSV with a current CSV and reports changes that can invalidate assumptions in a data or machine-learning pipeline.

It uses Population Stability Index (PSI) for numeric columns, Total Variation Distance (TVD) for categorical columns, and an explicit missingness check. Every result includes the underlying score, status, and summary statistics so an alert can be investigated rather than merely acknowledged.

> Part of the [ML Reliability Toolkit](https://github.com/hieutran-tud/hieutran-tud), a set of focused Python tools for dependable data and machine-learning workflows.

## When to use it

Use it as a batch check before scoring or retraining when you need a transparent drift signal.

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

## Proof of use — reproducible example

Run the monitor against the versioned reference/current fixture pair included in this repository:

```bash
python -m data_drift examples/reference.csv examples/current.csv --columns plan,monthly_spend
```

The included reference/current datasets produce a drift signal:

```text
$ data-drift examples/reference.csv examples/current.csv --columns plan,monthly_spend
Data Drift Report
Status: DRIFT
Rows: reference=5, current=5
```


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
