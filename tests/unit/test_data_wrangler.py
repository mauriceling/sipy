import pandas as pd
import pytest

from libsipy.data_wrangler import (
    df_add,
    df_extract,
    df_merge,
    df_melt,
    df_pivot,
    df_remove,
    flatten,
)


@pytest.fixture
def sample_dataframe():
    return pd.DataFrame(
        {
            "group": ["A", "A", "B", "B"],
            "value": [10, 12, 20, 22],
            "other": [1.0, 2.0, 3.0, 4.0],
        }
    )


@pytest.mark.parametrize(
    ("nested", "expected"),
    [
        ([], []),
        ([1, 2, 3], [1, 2, 3]),
        ([1, [2, 3], [4, [5]]], [1, 2, 3, 4, 5]),
    ],
)
def test_flatten(nested, expected):
    assert flatten(nested) == expected


def test_df_extract_all_columns_as_lists(sample_dataframe):
    assert df_extract(sample_dataframe, columns="all", rtype="list") == [
        ["A", "A", "B", "B"],
        [10, 12, 20, 22],
        [1.0, 2.0, 3.0, 4.0],
    ]


def test_df_extract_accepts_uppercase_all():
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})

    assert df_extract(df, columns="ALL", rtype="list") == [[1, 2], [3, 4]]


def test_df_extract_one_and_multiple_columns(sample_dataframe):
    assert df_extract(sample_dataframe, columns="value", rtype="list") == [10, 12, 20, 22]
    assert df_extract(sample_dataframe, columns="value|other", rtype="list") == [
        [10, 12, 20, 22],
        [1.0, 2.0, 3.0, 4.0],
    ]


def test_df_extract_missing_column_raises_key_error(sample_dataframe):
    with pytest.raises(KeyError):
        df_extract(sample_dataframe, columns="missing", rtype="list")


def test_df_remove_does_not_modify_source_dataframe(sample_dataframe):
    original = sample_dataframe.copy(deep=True)

    removed = df_remove(sample_dataframe, "other")

    assert removed.columns.tolist() == ["group", "value"]
    pd.testing.assert_frame_equal(sample_dataframe, original)


def test_df_add_mutates_source_dataframe_as_current_api_behavior():
    df = pd.DataFrame({"id": [1, 2]})

    returned = df_add(df, [10, 20], "value")

    assert returned is df
    assert df.to_dict("list") == {"id": [1, 2], "value": [10, 20]}


def test_df_melt(sample_dataframe):
    melted = df_melt(
        sample_dataframe,
        id_vars=["group"],
        var_name="measure",
        value_name="reading",
    )

    assert melted.columns.tolist() == ["group", "measure", "reading"]
    assert len(melted) == 8
    assert set(melted["measure"]) == {"value", "other"}


def test_df_pivot_known_layout():
    df = pd.DataFrame(
        {
            "subject": ["A", "A", "B", "B"],
            "value": [10, 12, 20, 22],
        }
    )

    pivoted = df_pivot(df, columns="subject", values="value")

    assert pivoted.columns.tolist() == ["A", "B"]
    assert pivoted.to_dict("list") == {"A": [10, 12], "B": [20, 22]}


def test_df_pivot_missing_column_raises_value_error():
    df = pd.DataFrame({"subject": ["A", "B"], "value": [10, 20]})

    with pytest.raises(ValueError, match="Columns not found"):
        df_pivot(df, columns="missing", values="value")


def test_df_merge_inner_join():
    left = pd.DataFrame({"id": [1, 2, 3], "left_value": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "right_value": [20, 30, 40]})

    merged = df_merge(left, right, on="id", how="inner")

    assert merged.to_dict("list") == {
        "id": [2, 3],
        "left_value": ["b", "c"],
        "right_value": [20, 30],
    }


def test_df_merge_cross_join():
    left = pd.DataFrame({"left_id": [1, 2]})
    right = pd.DataFrame({"right_id": ["a", "b"]})

    merged = df_merge(left, right, on="ignored", how="cross")

    assert merged.to_dict("list") == {
        "left_id": [1, 1, 2, 2],
        "right_id": ["a", "b", "a", "b"],
    }


def test_df_merge_left_join():
    left = pd.DataFrame({"id": [1, 2, 3], "left_value": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "right_value": [20, 30, 40]})

    merged = df_merge(left, right, on="id", how="left")

    assert merged["id"].tolist() == [1, 2, 3]
    assert merged["left_value"].tolist() == ["a", "b", "c"]
    assert pd.isna(merged.loc[0, "right_value"])
    assert merged.loc[1, "right_value"] == 20
    assert merged.loc[2, "right_value"] == 30


def test_df_merge_right_join():
    left = pd.DataFrame({"id": [1, 2, 3], "left_value": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "right_value": [20, 30, 40]})

    merged = df_merge(left, right, on="id", how="right")

    assert merged["id"].tolist() == [2, 3, 4]
    assert merged.loc[0, "left_value"] == "b"
    assert merged.loc[1, "left_value"] == "c"
    assert pd.isna(merged.loc[2, "left_value"])
    assert merged["right_value"].tolist() == [20, 30, 40]


def test_df_merge_outer_join():
    left = pd.DataFrame({"id": [1, 2, 3], "left_value": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "right_value": [20, 30, 40]})

    merged = df_merge(left, right, on="id", how="outer")

    assert merged["id"].tolist() == [1, 2, 3, 4]
    assert merged["left_value"].tolist()[:3] == ["a", "b", "c"]
    assert pd.isna(merged.loc[3, "left_value"])
    assert pd.isna(merged.loc[0, "right_value"])
    assert merged.loc[1, "right_value"] == 20
    assert merged.loc[2, "right_value"] == 30
    assert merged.loc[3, "right_value"] == 40


def test_df_merge_multiple_columns():
    left = pd.DataFrame(
        {
            "group": ["A", "A", "B"],
            "period": [1, 2, 1],
            "left_value": [10, 20, 30],
        }
    )
    right = pd.DataFrame(
        {
            "group": ["A", "B", "B"],
            "period": [1, 1, 2],
            "right_value": [100, 300, 400],
        }
    )

    merged = df_merge(left, right, on="group|period", how="inner")

    assert merged.to_dict("list") == {
        "group": ["A", "B"],
        "period": [1, 1],
        "left_value": [10, 30],
        "right_value": [100, 300],
    }


def test_df_merge_missing_column_raises_value_error():
    left = pd.DataFrame({"id": [1, 2], "left_value": [10, 20]})
    right = pd.DataFrame({"other_id": [1, 2], "right_value": [100, 200]})

    with pytest.raises(ValueError, match="Merge failed"):
        df_merge(left, right, on="id", how="inner")


def test_df_merge_invalid_join_type_raises_value_error():
    left = pd.DataFrame({"id": [1, 2], "left_value": [10, 20]})
    right = pd.DataFrame({"id": [1, 2], "right_value": [100, 200]})

    with pytest.raises(ValueError, match="Merge failed"):
        df_merge(left, right, on="id", how="sideways")


def test_df_merge_does_not_modify_sources():
    left = pd.DataFrame({"id": [1, 2], "left_value": [10, 20]})
    right = pd.DataFrame({"id": [2, 3], "right_value": [200, 300]})
    left_original = left.copy(deep=True)
    right_original = right.copy(deep=True)

    df_merge(left, right, on="id", how="inner")

    pd.testing.assert_frame_equal(left, left_original)
    pd.testing.assert_frame_equal(right, right_original)


def test_df_extract_dataframe_all_columns_is_independent_copy(sample_dataframe):
    original = sample_dataframe.copy(deep=True)

    extracted = df_extract(sample_dataframe, columns=" ALL ", rtype=" DataFrame ")

    assert isinstance(extracted, pd.DataFrame)
    assert extracted is not sample_dataframe
    pd.testing.assert_frame_equal(extracted, original)

    extracted.loc[0, "value"] = 999
    pd.testing.assert_frame_equal(sample_dataframe, original)


def test_df_extract_dataframe_one_column_remains_dataframe(sample_dataframe):
    extracted = df_extract(sample_dataframe, columns=" value ", rtype="dataframe")

    assert isinstance(extracted, pd.DataFrame)
    assert extracted.columns.tolist() == ["value"]
    assert extracted["value"].tolist() == [10, 12, 20, 22]


def test_df_extract_dataframe_multiple_columns_preserves_order(sample_dataframe):
    extracted = df_extract(
        sample_dataframe,
        columns="other | group",
        rtype="DATAFRAME",
    )

    assert extracted.columns.tolist() == ["other", "group"]
    assert extracted.to_dict("list") == {
        "other": [1.0, 2.0, 3.0, 4.0],
        "group": ["A", "A", "B", "B"],
    }


@pytest.mark.parametrize("rtype", ["series", "", "data-frame"])
def test_df_extract_invalid_return_type_raises_value_error(sample_dataframe, rtype):
    with pytest.raises(ValueError, match="Unsupported rtype"):
        df_extract(sample_dataframe, columns="value", rtype=rtype)


@pytest.mark.parametrize("columns", ["", " ", "value|", "|value", "value||other", "all|value"])
def test_df_extract_malformed_columns_raise_value_error(sample_dataframe, columns):
    with pytest.raises(ValueError):
        df_extract(sample_dataframe, columns=columns, rtype="list")


def test_df_extract_dataframe_missing_column_raises_key_error(sample_dataframe):
    with pytest.raises(KeyError):
        df_extract(sample_dataframe, columns="value|missing", rtype="dataframe")


def test_df_extract_does_not_modify_source_dataframe(sample_dataframe):
    original = sample_dataframe.copy(deep=True)

    df_extract(sample_dataframe, columns="value|other", rtype="list")
    df_extract(sample_dataframe, columns="value|other", rtype="dataframe")

    pd.testing.assert_frame_equal(sample_dataframe, original)


def test_df_remove_multiple_columns_returns_new_dataframe(sample_dataframe):
    removed = df_remove(sample_dataframe, "value | other")

    assert removed is not sample_dataframe
    assert removed.columns.tolist() == ["group"]


@pytest.mark.parametrize("columns", ["", "value|", "all"])
def test_df_remove_invalid_or_missing_columns_raise(sample_dataframe, columns):
    expected_error = ValueError if columns != "all" else KeyError
    with pytest.raises(expected_error):
        df_remove(sample_dataframe, columns)


def test_df_add_replaces_existing_column_in_place():
    df = pd.DataFrame({"id": [1, 2], "value": [10, 20]})

    returned = df_add(df, [100, 200], " value ")

    assert returned is df
    assert df["value"].tolist() == [100, 200]


@pytest.mark.parametrize("column_name", ["", "   "])
def test_df_add_empty_column_name_raises_value_error(column_name):
    with pytest.raises(ValueError, match="column_name"):
        df_add(pd.DataFrame({"id": [1]}), [10], column_name)


def test_df_add_invalid_data_length_raises_value_error():
    with pytest.raises(ValueError):
        df_add(pd.DataFrame({"id": [1, 2]}), [10], "value")


def test_df_melt_returns_new_dataframe_without_modifying_source(sample_dataframe):
    original = sample_dataframe.copy(deep=True)

    melted = df_melt(
        sample_dataframe,
        id_vars=["group"],
        var_name="measure",
        value_name="reading",
    )

    assert melted is not sample_dataframe
    pd.testing.assert_frame_equal(sample_dataframe, original)


def test_df_melt_missing_id_column_raises_key_error(sample_dataframe):
    with pytest.raises(KeyError):
        df_melt(
            sample_dataframe,
            id_vars=["missing"],
            var_name="measure",
            value_name="reading",
        )


@pytest.fixture
def pivot_dataframe():
    return pd.DataFrame(
        {
            "group": ["A", "A", "B", "B"],
            "period": ["x", "x", "x", "y"],
            "value": [10, 12, 20, 22],
            "other": [1, 2, 3, 4],
        }
    )


def test_df_pivot_multiple_pivot_columns(pivot_dataframe):
    original = pivot_dataframe.copy(deep=True)

    pivoted = df_pivot(pivot_dataframe, columns="group|period", values="value")

    assert isinstance(pivoted.columns, pd.MultiIndex)
    assert pivoted.columns.tolist() == [("A", "x"), ("B", "x"), ("B", "y")]
    assert pivoted.columns.names == ["group", "period"]
    assert pivoted.loc[0, ("A", "x")] == 10
    assert pivoted.loc[1, ("A", "x")] == 12
    assert pivoted.loc[0, ("B", "x")] == 20
    assert pivoted.loc[0, ("B", "y")] == 22
    assert pd.isna(pivoted.loc[1, ("B", "x")])
    pd.testing.assert_frame_equal(pivot_dataframe, original)


def test_df_pivot_multiple_value_columns(pivot_dataframe):
    pivoted = df_pivot(pivot_dataframe, columns="group", values="value|other")

    assert isinstance(pivoted.columns, pd.MultiIndex)
    assert pivoted.columns.tolist() == [
        ("value", "A"),
        ("value", "B"),
        ("other", "A"),
        ("other", "B"),
    ]
    assert pivoted.columns.names == [None, "group"]
    assert pivoted[("value", "A")].tolist() == [10, 12]
    assert pivoted[("value", "B")].tolist() == [20, 22]
    assert pivoted[("other", "A")].tolist() == [1, 2]
    assert pivoted[("other", "B")].tolist() == [3, 4]


def test_df_pivot_multiple_pivot_and_value_columns(pivot_dataframe):
    pivoted = df_pivot(
        pivot_dataframe,
        columns="group|period",
        values="value|other",
    )

    assert isinstance(pivoted.columns, pd.MultiIndex)
    assert pivoted.columns.tolist() == [
        ("value", "A", "x"),
        ("value", "B", "x"),
        ("value", "B", "y"),
        ("other", "A", "x"),
        ("other", "B", "x"),
        ("other", "B", "y"),
    ]
    assert pivoted.columns.names == [None, "group", "period"]
    assert pivoted.loc[1, ("value", "A", "x")] == 12
    assert pivoted.loc[0, ("other", "B", "y")] == 4


def test_df_pivot_missing_value_column_raises_value_error(pivot_dataframe):
    with pytest.raises(ValueError, match="Columns not found"):
        df_pivot(pivot_dataframe, columns="group", values="value|missing")


@pytest.mark.parametrize(
    ("columns", "values"),
    [
        ("", "value"),
        ("group|", "value"),
        ("group|group", "value"),
        ("group", ""),
        ("group", "value|value"),
    ],
)
def test_df_pivot_malformed_or_duplicate_specifications_raise_value_error(
    pivot_dataframe,
    columns,
    values,
):
    with pytest.raises(ValueError):
        df_pivot(pivot_dataframe, columns=columns, values=values)


@pytest.mark.parametrize(
    ("left", "right", "expected_columns"),
    [
        (
            pd.DataFrame({"_cross_key": [1, 2], "left_value": ["a", "b"]}),
            pd.DataFrame({"right_id": ["x", "y"]}),
            ["_cross_key", "left_value", "right_id"],
        ),
        (
            pd.DataFrame({"left_id": [1, 2]}),
            pd.DataFrame({"_cross_key": ["x", "y"], "right_value": [10, 20]}),
            ["left_id", "_cross_key", "right_value"],
        ),
        (
            pd.DataFrame({"_cross_key": [1, 2], "left_value": ["a", "b"]}),
            pd.DataFrame({"_cross_key": ["x", "y"], "right_value": [10, 20]}),
            ["_cross_key_x", "left_value", "_cross_key_y", "right_value"],
        ),
    ],
)
def test_df_merge_cross_join_preserves_existing_cross_key_columns(
    left,
    right,
    expected_columns,
):
    left_original = left.copy(deep=True)
    right_original = right.copy(deep=True)

    merged = df_merge(left, right, on=None, how=" CROSS ")

    assert merged.columns.tolist() == expected_columns
    assert len(merged) == 4
    pd.testing.assert_frame_equal(left, left_original)
    pd.testing.assert_frame_equal(right, right_original)


def test_df_merge_cross_join_preserves_cross_key_values():
    left = pd.DataFrame({"_cross_key": [1, 2]})
    right = pd.DataFrame({"_cross_key": ["a", "b"]})

    merged = df_merge(left, right, on="ignored", how="cross")

    assert merged.to_dict("list") == {
        "_cross_key_x": [1, 1, 2, 2],
        "_cross_key_y": ["a", "b", "a", "b"],
    }


def test_df_merge_accepts_list_of_merge_columns():
    left = pd.DataFrame({"group": ["A", "B"], "period": [1, 1], "value": [10, 20]})
    right = pd.DataFrame(
        {"group": ["A", "B"], "period": [1, 2], "other": [100, 200]}
    )

    merged = df_merge(left, right, on=["group", "period"], how="inner")

    assert merged.to_dict("list") == {
        "group": ["A"],
        "period": [1],
        "value": [10],
        "other": [100],
    }


@pytest.mark.parametrize("on", [None, "", [], ["group", ""]])
def test_df_merge_invalid_non_cross_on_raises_value_error(on):
    left = pd.DataFrame({"group": ["A"]})
    right = pd.DataFrame({"group": ["A"]})

    with pytest.raises(ValueError, match="Merge failed"):
        df_merge(left, right, on=on, how="inner")
