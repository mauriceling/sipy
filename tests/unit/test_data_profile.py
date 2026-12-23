"""P17-02: schema, data-quality and descriptive profiling."""
import json

import pandas as pd
import pytest

from libsipy import data_profile


@pytest.fixture
def df():
    return pd.DataFrame({
        "id": [1, 2, 2, 4],
        "age": [30.0, 40.0, 40.0, None],
        "group": ["A", "B", "B", "A"],
        "when": pd.to_datetime(
            ["2026-01-01", "2026-01-03", None, "2026-01-02"]),
        "flag": [True, False, True, True],
    })


def test_schema(df):
    report = data_profile.schema(df)
    assert report["rows"] == 4 and report["columns"] == 5
    age = report["column_details"][1]
    assert age["kind"] == "numeric"
    assert age["non_null"] == 3 and age["missing"] == 1
    assert age["missing_pct"] == 25.0
    assert report["total_memory_bytes"] >= report["index_memory_bytes"]
    assert "4 rows x 5 columns" in data_profile.format_schema(report)


def test_missingness(df):
    report = data_profile.missingness(df)
    assert report["missing_cells"] == 2
    assert report["total_cells"] == 20
    assert report["missing_pct"] == 10.0


def test_uniqueness(df):
    columns = {c["name"]: c
               for c in data_profile.uniqueness(df)["columns"]}
    assert columns["id"]["distinct"] == 3
    assert columns["id"]["singletons"] == 2
    assert columns["id"]["distinct_ratio"] == 0.75
    assert columns["group"]["singletons"] == 0


def test_duplicates_keep_modes_and_subset(df):
    first = data_profile.duplicates(df, subset=["id", "group"])
    assert first["duplicated_rows"] == 1
    assert first["rows_in_duplicate_groups"] == 2
    last = data_profile.duplicates(df, subset=["id"], keep="last")
    assert last["duplicated_rows"] == 1
    none = data_profile.duplicates(df, subset=["id"], keep="none")
    assert none["duplicated_rows"] == 2
    with pytest.raises(ValueError, match="Unknown subset"):
        data_profile.duplicates(df, subset=["nope"])
    with pytest.raises(ValueError, match="keep"):
        data_profile.duplicates(df, keep="middle")


def test_describe_columns(df):
    columns = {c["name"]: c
               for c in data_profile.describe_columns(df, top_n=2)["columns"]}
    age = columns["age"]
    assert age["count"] == 3
    assert age["mean"] == pytest.approx(110.0 / 3)
    assert age["median"] == 40.0 and age["min"] == 30.0
    assert columns["group"]["top"] == [
        {"value": "A", "frequency": 2},
        {"value": "B", "frequency": 2}]
    assert columns["when"]["min"] == "2026-01-01T00:00:00"
    assert columns["when"]["missing"] == 1
    assert columns["flag"]["kind"] == "categorical"


def test_empty_and_all_missing():
    empty = pd.DataFrame({"a": pd.Series([], dtype=float)})
    report = data_profile.profile(empty)
    assert report["schema"]["column_details"][0]["missing_pct"] == 0.0
    assert report["describe"]["columns"][0]["mean"] is None
    assert report["uniqueness"]["columns"][0]["distinct_ratio"] is None
    zero_col = data_profile.profile(pd.DataFrame(index=[0, 1]))
    assert zero_col["missingness"]["total_cells"] == 0
    assert zero_col["missingness"]["missing_pct"] == 0.0
    all_missing = pd.DataFrame({"a": [None, None]})
    described = data_profile.describe_columns(all_missing)["columns"][0]
    assert described["count"] == 0 and described["top"] == []


def test_unhashable_and_mixed_do_not_crash():
    frame = pd.DataFrame({"items": [[1], [1], [2]], "mixed": [1, "x", 1]})
    report = data_profile.profile(frame)
    items = report["uniqueness"]["columns"][0]
    assert items["unsupported"] == "unhashable values"
    assert items["distinct"] is None
    described = {c["name"]: c for c in report["describe"]["columns"]}
    assert described["items"]["unsupported"] == "unhashable values"
    assert described["mixed"]["distinct"] == 2
    json.dumps(report)


def test_profile_json_serialisable(df):
    json.dumps(data_profile.profile(df))
    text = data_profile.format_profile(data_profile.profile(df))
    assert "Missing cells: 2 of 20" in text
    assert "Duplicated rows" in text


def test_non_dataframe_rejected():
    with pytest.raises(TypeError):
        data_profile.schema([1, 2])


# --- command integration ---------------------------------------------------

@pytest.fixture
def shell(df):
    sipy = pytest.importorskip("sipy")
    instance = sipy.SiPy_Shell.__new__(sipy.SiPy_Shell)
    instance.data = {"patients": df}
    return instance


def test_profile_commands(shell):
    assert "4 rows x 5 columns" in shell.do_profile(
        ["schema", "patients"], {})
    assert "Missing cells: 2 of 20" in shell.do_profile(
        ["missing", "patients"], {})
    assert "distinct=3" in shell.do_profile(["unique", "patients"], {})
    result = shell.do_profile(
        ["duplicates", "patients"], {"columns": "id", "keep": "none"})
    assert "Duplicated rows (keep=none" in result
    assert "age (numeric)" in shell.do_profile(
        ["describe", "patients"], {"top": "1"})
    assert "Missing cells" in shell.do_profile(["patients"], {})
    with pytest.raises(ValueError, match="Unknown variable"):
        shell.do_profile(["schema", "missing_var"], {})
    with pytest.raises(ValueError, match="no options"):
        shell.do_profile(["schema", "patients"], {"bogus": "1"})


def test_unhashable_formatted_output_and_command():
    frame = pd.DataFrame({"items": [[1], [1], [2]]})
    text = data_profile.format_profile(data_profile.profile(frame))
    assert "unsupported (unhashable values)" in text
    sipy = pytest.importorskip("sipy")
    instance = sipy.SiPy_Shell.__new__(sipy.SiPy_Shell)
    instance.data = {"frame": frame}
    assert "unsupported" in instance.do_profile(["frame"], {})
    # duplicates command must not crash on unhashable values
    assert "Duplicated rows" in instance.do_profile(
        ["duplicates", "frame"], {})
    # formatted path with explicitly unsupported duplicate metrics
    report = data_profile.profile(frame)
    report["duplicates"] = {
        "subset": ["items"], "keep": "first",
        "duplicated_rows": None, "rows_in_duplicate_groups": None,
        "unsupported": "unhashable values"}
    assert "unsupported (unhashable values)" in \
        data_profile.format_profile(report)


def test_schema_memory_accounting():
    frame = pd.DataFrame(
        {"a": [1, 2, 3], "b": ["x", "yy", "zzz"]},
        index=pd.Index(["row-one", "row-two", "row-three"], name="label"))
    report = data_profile.schema(frame)
    expected_columns = [
        int(frame[name].memory_usage(deep=True, index=False))
        for name in frame.columns]
    assert [c["memory_bytes"] for c in report["column_details"]] == \
        expected_columns
    assert report["index_memory_bytes"] == int(
        frame.index.memory_usage(deep=True))
    assert report["total_memory_bytes"] == int(
        frame.memory_usage(deep=True).sum())
    assert report["total_memory_bytes"] == \
        sum(expected_columns) + report["index_memory_bytes"]


def test_unsupported_value_not_stringified():
    class Token:
        def __str__(self):
            return "A"
        __repr__ = __str__
    frame = pd.DataFrame({"v": pd.Series([Token(), "A", "A"], dtype=object)})
    described = data_profile.describe_columns(frame)["columns"][0]
    values = [item["value"] for item in described["top"]]
    assert "A" in values
    assert {"unsupported": True, "type": "Token"} in values
    json.dumps(data_profile.profile(frame))
