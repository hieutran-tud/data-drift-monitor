"""Dependency-light distribution drift checks for tabular data."""

from .core import (
    ColumnDrift,
    DriftReport,
    DriftStatus,
    compare_datasets,
    read_csv,
)

__all__ = ["ColumnDrift", "DriftReport", "DriftStatus", "compare_datasets", "read_csv"]
