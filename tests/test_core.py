from data_drift.core import DriftError, compare_datasets


def test_identical_datasets_are_stable():
    rows = [{"age": "20", "plan": "basic"}, {"age": "30", "plan": "pro"}]

    report = compare_datasets(rows, rows, reference_columns=["age", "plan"], current_columns=["age", "plan"])

    assert not report.is_drifted
    assert all(column.status == "stable" for column in report.columns)


def test_numeric_shift_is_detected():
    reference = [{"score": str(value)} for value in range(0, 100, 10)]
    current = [{"score": str(value)} for value in range(100, 200, 10)]

    report = compare_datasets(reference, current, reference_columns=["score"], current_columns=["score"])
    column = report.columns[0]

    assert column.kind == "numeric"
    assert column.status == "drift"
    assert column.details["metric"] == "psi"


def test_categorical_shift_and_missingness_are_reported():
    reference = [{"plan": "basic"}] * 8 + [{"plan": "pro"}] * 2
    current = [{"plan": "enterprise"}] * 9 + [{"plan": ""}]

    report = compare_datasets(reference, current, reference_columns=["plan"], current_columns=["plan"])
    column = report.columns[0]

    assert column.kind == "categorical"
    assert column.status == "drift"
    assert "enterprise" in column.details["new_categories"]
    assert column.current_missing_rate == 0.1


def test_schema_changes_and_column_selection_are_explicit():
    reference = [{"a": "1", "b": "x"}]
    current = [{"a": "2", "c": "y"}]

    report = compare_datasets(
        reference,
        current,
        reference_columns=["a", "b"],
        current_columns=["a", "c"],
        columns=["a"],
    )

    assert report.missing_columns == ["b"]
    assert report.added_columns == ["c"]
    assert report.is_drifted
    assert [column.name for column in report.columns] == ["a"]

    try:
        compare_datasets(reference, current, columns=["missing"])
    except DriftError as error:
        assert "not found" in str(error)
    else:
        raise AssertionError("Expected DriftError")
