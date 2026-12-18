import pandas as pd
import pytest

from libsipy.data_wrangler import (
    df_extract,
    df_merge,
    df_melt,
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


def test_df_merge_inner_join():
    left = pd.DataFrame({"id": [1, 2, 3], "left_value": ["a", "b", "c"]})
    right = pd.DataFrame({"id": [2, 3, 4], "right_value": [20, 30, 40]})

    merged = df_merge(left, right, on="id", how="inner")

    assert merged.to_dict("list") == {
        "id": [2, 3],
        "left_value": ["b", "c"],
        "right_value": [20, 30],
    }
