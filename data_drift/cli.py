"""Command-line interface for comparing reference and current datasets."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import DriftError, compare_datasets, read_csv
from .render import render_json, render_markdown, render_terminal


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data-drift",
        description="Compare two CSV datasets for distribution and missingness drift.",
    )
    parser.add_argument("reference", type=Path, help="baseline/reference CSV")
    parser.add_argument("current", type=Path, help="new/current CSV")
    parser.add_argument(
        "--columns",
        help="comma-separated columns to compare (default: all common columns)",
    )
    parser.add_argument("--bins", type=int, default=10, help="numeric histogram bins (default: 10)")
    parser.add_argument(
        "--format",
        choices=("terminal", "markdown", "json"),
        default="terminal",
        help="report format (default: terminal)",
    )
    parser.add_argument("--output", type=Path, help="write the report to a file")
    parser.add_argument(
        "--fail-on",
        choices=("watch", "drift"),
        default="drift",
        help="exit 1 at this status or above (default: drift)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        reference_rows, reference_columns = read_csv(args.reference)
        current_rows, current_columns = read_csv(args.current)
        columns = [column.strip() for column in args.columns.split(",") if column.strip()] if args.columns else None
        report = compare_datasets(
            reference_rows,
            current_rows,
            reference_columns=reference_columns,
            current_columns=current_columns,
            columns=columns,
            bins=args.bins,
        )
        if args.format == "json":
            rendered = render_json(report)
        elif args.format == "markdown":
            rendered = render_markdown(report)
        else:
            rendered = render_terminal(report)
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
        if args.fail_on == "watch":
            should_fail = bool(
                report.missing_columns
                or report.added_columns
                or report.watched_columns
                or report.drifted_columns
            )
        else:
            should_fail = report.is_drifted
        return 1 if should_fail else 0
    except DriftError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
