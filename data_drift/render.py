"""Render drift reports for humans and automation."""

from __future__ import annotations

import json

from .core import ColumnDrift, DriftReport


def render_json(report: DriftReport) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n"


def render_terminal(report: DriftReport) -> str:
    status = "DRIFT" if report.is_drifted else ("WATCH" if report.watched_columns else "STABLE")
    lines = [
        "Data Drift Report",
        f"Status: {status}",
        f"Rows: reference={report.reference_rows}, current={report.current_rows}",
    ]
    if report.missing_columns:
        lines.append(f"Missing columns: {', '.join(report.missing_columns)}")
    if report.added_columns:
        lines.append(f"Added columns: {', '.join(report.added_columns)}")
    if report.columns:
        lines.extend(["", "Columns"])
        lines.extend(_format_column(column) for column in report.columns)
    return "\n".join(lines) + "\n"


def render_markdown(report: DriftReport) -> str:
    status = "DRIFT" if report.is_drifted else ("WATCH" if report.watched_columns else "STABLE")
    lines = [
        "# Data Drift Report",
        "",
        f"**Status:** {status}  ",
        f"**Rows:** reference={report.reference_rows}, current={report.current_rows}",
        "",
        "## Column results",
        "",
        "| Column | Kind | Status | Score | Missingness delta | Details |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    if not report.columns:
        lines.append("| - | - | - | 0 | 0 | No common columns. |")
    else:
        lines.extend(
            f"| {column.name} | {column.kind} | {column.status} | {column.drift_score:.4f} | "
            f"{column.missing_rate_delta:.2%} | {_escape(str(column.details))} |"
            for column in report.columns
        )
    if report.missing_columns or report.added_columns:
        lines.extend(["", "## Schema changes", ""])
        if report.missing_columns:
            lines.append(f"- Missing from current data: {', '.join(report.missing_columns)}")
        if report.added_columns:
            lines.append(f"- Added in current data: {', '.join(report.added_columns)}")
    lines.append("")
    return "\n".join(lines)


def _format_column(column: ColumnDrift) -> str:
    return (
        f"- [{column.status.upper():6}] {column.name} ({column.kind}) "
        f"score={column.drift_score:.4f}, missingness={column.missing_rate_delta:.2%}"
    )


def _escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
