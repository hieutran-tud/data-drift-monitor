"""Deterministic tabular drift calculations with no dataframe dependency."""

from __future__ import annotations

import csv
import json
import math
from bisect import bisect_right
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Literal

DriftStatus = Literal["stable", "watch", "drift"]


class DriftError(ValueError):
    """Raised when input datasets cannot be compared safely."""


@dataclass(frozen=True)
class ColumnDrift:
    name: str
    kind: str
    reference_count: int
    current_count: int
    reference_missing_rate: float
    current_missing_rate: float
    missing_rate_delta: float
    drift_score: float
    status: DriftStatus
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class DriftReport:
    reference_rows: int
    current_rows: int
    missing_columns: list[str]
    added_columns: list[str]
    columns: list[ColumnDrift]

    @property
    def drifted_columns(self) -> list[ColumnDrift]:
        return [column for column in self.columns if column.status == "drift"]

    @property
    def watched_columns(self) -> list[ColumnDrift]:
        return [column for column in self.columns if column.status == "watch"]

    @property
    def is_drifted(self) -> bool:
        return bool(self.missing_columns or self.added_columns or self.drifted_columns)

    def to_dict(self) -> dict[str, Any]:
        return {
            "reference_rows": self.reference_rows,
            "current_rows": self.current_rows,
            "missing_columns": self.missing_columns,
            "added_columns": self.added_columns,
            "is_drifted": self.is_drifted,
            "drifted_columns": [column.name for column in self.drifted_columns],
            "watched_columns": [column.name for column in self.watched_columns],
            "columns": [asdict(column) for column in self.columns],
        }


def read_csv(path: str | Path) -> tuple[list[dict[str, str]], list[str]]:
    """Read a UTF-8 CSV and return rows with its exact header."""

    try:
        with Path(path).open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise DriftError("Dataset has no header row.")
            return [dict(row) for row in reader], list(reader.fieldnames)
    except OSError as error:
        raise DriftError(f"Could not read dataset: {error}") from error


def compare_datasets(
    reference_rows: Iterable[dict[str, Any]],
    current_rows: Iterable[dict[str, Any]],
    *,
    reference_columns: Iterable[str] | None = None,
    current_columns: Iterable[str] | None = None,
    columns: Iterable[str] | None = None,
    bins: int = 10,
) -> DriftReport:
    """Compare common columns using PSI for numeric data and TVD for categories."""

    if bins < 2:
        raise DriftError("bins must be at least 2.")
    reference = list(reference_rows)
    current = list(current_rows)
    reference_names = set(reference_columns or (reference[0].keys() if reference else ()))
    current_names = set(current_columns or (current[0].keys() if current else ()))
    missing_columns = sorted(reference_names - current_names)
    added_columns = sorted(current_names - reference_names)
    selected = set(columns) if columns is not None else reference_names & current_names
    unknown = selected - reference_names - current_names
    if unknown:
        raise DriftError(f"Requested columns not found in either dataset: {sorted(unknown)}")

    results = [
        _compare_column(
            name,
            [row.get(name) for row in reference],
            [row.get(name) for row in current],
            bins=bins,
        )
        for name in sorted(selected & reference_names & current_names)
    ]
    return DriftReport(
        reference_rows=len(reference),
        current_rows=len(current),
        missing_columns=missing_columns,
        added_columns=added_columns,
        columns=results,
    )


def _compare_column(
    name: str,
    reference_values: list[Any],
    current_values: list[Any],
    *,
    bins: int,
) -> ColumnDrift:
    reference_non_null = [value for value in reference_values if not _is_null(value)]
    current_non_null = [value for value in current_values if not _is_null(value)]
    kind = _infer_kind([*reference_non_null, *current_non_null])
    if kind == "numeric":
        distribution_score, details = _numeric_drift(reference_non_null, current_non_null, bins)
    else:
        distribution_score, details = _categorical_drift(reference_non_null, current_non_null)
    reference_missing_rate = _missing_rate(reference_values)
    current_missing_rate = _missing_rate(current_values)
    missing_rate_delta = abs(current_missing_rate - reference_missing_rate)
    drift_score = max(distribution_score, missing_rate_delta)
    status = _status_for_score(drift_score)
    if missing_rate_delta >= 0.25:
        status = "drift"
    elif missing_rate_delta >= 0.10 and status == "stable":
        status = "watch"
    details = {
        **details,
        "distribution_score": round(distribution_score, 6),
        "missingness_changed": round(missing_rate_delta, 6),
    }
    return ColumnDrift(
        name=name,
        kind=kind,
        reference_count=len(reference_non_null),
        current_count=len(current_non_null),
        reference_missing_rate=round(reference_missing_rate, 6),
        current_missing_rate=round(current_missing_rate, 6),
        missing_rate_delta=round(missing_rate_delta, 6),
        drift_score=round(drift_score, 6),
        status=status,
        details=details,
    )


def _numeric_drift(
    reference_values: list[Any],
    current_values: list[Any],
    bins: int,
) -> tuple[float, dict[str, Any]]:
    reference = [_as_float(value) for value in reference_values]
    current = [_as_float(value) for value in current_values]
    if not reference or not current:
        return (1.0 if reference != current else 0.0), {
            "reason": "one dataset has no non-null numeric observations",
        }
    reference_mean = sum(reference) / len(reference)
    current_mean = sum(current) / len(current)
    reference_std = _population_std(reference, reference_mean)
    current_std = _population_std(current, current_mean)
    low, high = min(reference), max(reference)
    if low == high:
        reference_equal = sum(value == low for value in reference) / len(reference)
        current_equal = sum(value == low for value in current) / len(current)
        score = _psi_from_proportions(
            [reference_equal, 1.0 - reference_equal],
            [current_equal, 1.0 - current_equal],
        )
    else:
        width = (high - low) / bins
        edges = [low + (width * index) for index in range(bins + 1)]
        reference_counts = _histogram(reference, edges)
        current_counts = _histogram(current, edges)
        reference_proportions = [count / len(reference) for count in reference_counts]
        current_proportions = [count / len(current) for count in current_counts]
        score = _psi_from_proportions(reference_proportions, current_proportions)
    return score, {
        "reference_mean": round(reference_mean, 6),
        "current_mean": round(current_mean, 6),
        "mean_delta": round(current_mean - reference_mean, 6),
        "reference_std": round(reference_std, 6),
        "current_std": round(current_std, 6),
        "bin_count": bins,
        "metric": "psi",
    }


def _categorical_drift(
    reference_values: list[Any],
    current_values: list[Any],
) -> tuple[float, dict[str, Any]]:
    if not reference_values or not current_values:
        return (1.0 if reference_values != current_values else 0.0), {
            "reason": "one dataset has no non-null categorical observations",
            "metric": "tvd",
        }
    categories = sorted({str(value) for value in [*reference_values, *current_values]})
    reference_counts = {category: 0 for category in categories}
    current_counts = {category: 0 for category in categories}
    for value in reference_values:
        reference_counts[str(value)] += 1
    for value in current_values:
        current_counts[str(value)] += 1
    reference_proportions = [reference_counts[category] / len(reference_values) for category in categories]
    current_proportions = [current_counts[category] / len(current_values) for category in categories]
    score = 0.5 * sum(
        abs(reference_value - current_value)
        for reference_value, current_value in zip(reference_proportions, current_proportions)
    )
    reference_categories = {str(value) for value in reference_values}
    current_categories = {str(value) for value in current_values}
    return score, {
        "metric": "tvd",
        "category_count": len(categories),
        "new_categories": sorted(current_categories - reference_categories),
    }


def _histogram(values: list[float], edges: list[float]) -> list[int]:
    counts = [0] * (len(edges) - 1)
    for value in values:
        index = min(max(bisect_right(edges, value) - 1, 0), len(counts) - 1)
        counts[index] += 1
    return counts


def _psi_from_proportions(reference: list[float], current: list[float]) -> float:
    epsilon = 1e-6
    return sum(
        (current_value - reference_value)
        * math.log((current_value + epsilon) / (reference_value + epsilon))
        for reference_value, current_value in zip(reference, current)
    )


def _infer_kind(values: list[Any]) -> str:
    if values and all(_is_number(value) for value in values):
        return "numeric"
    return "categorical"


def _is_number(value: Any) -> bool:
    try:
        parsed = float(str(value).strip())
    except (TypeError, ValueError):
        return False
    return math.isfinite(parsed)


def _as_float(value: Any) -> float:
    return float(str(value).strip())


def _is_null(value: Any) -> bool:
    return value is None or str(value).strip().lower() in {"", "null"}


def _missing_rate(values: list[Any]) -> float:
    return sum(1 for value in values if _is_null(value)) / len(values) if values else 0.0


def _population_std(values: list[float], mean: float) -> float:
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _status_for_score(score: float) -> DriftStatus:
    if score < 0.10:
        return "stable"
    if score < 0.25:
        return "watch"
    return "drift"
