from data_drift.core import compare_datasets
from data_drift.render import render_json, render_markdown, render_terminal


def test_renderers_include_column_status():
    report = compare_datasets(
        [{"value": "1"}, {"value": "2"}],
        [{"value": "1"}, {"value": "2"}],
        reference_columns=["value"],
        current_columns=["value"],
    )

    assert "Data Drift Report" in render_terminal(report)
    assert "| value | numeric | stable |" in render_markdown(report)
    assert '"is_drifted": false' in render_json(report)
