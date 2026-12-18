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
