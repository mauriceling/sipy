"""P17-02: validated data import/export and command integration."""
import json

import pandas as pd
import pytest

from libsipy import data_io


@pytest.fixture
def df():
    return pd.DataFrame({
        "id": [1, 2, 3],
        "age": [30.0, None, 41.0],
        "group": ["A", "B", "A"],
    })


def test_csv_options(tmp_path):
    path = tmp_path / "data.txt"
    path.write_text("id;age;when\n1;30;2026-01-02\n2;NA;2026-01-03\n",
                    encoding="utf-8")
    result = data_io.read_data(
        path, format="csv", delimiter=";", na_values="NA",
        dtype="id:int", parse_dates="when", columns="id,when")
    assert list(result.columns) == ["id", "when"]
    assert str(result["id"].dtype) == "int64"
    assert str(result["when"].dtype).startswith("datetime64")


def test_csv_header_names_skip_and_nrows(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("junk\n1,2\n3,4\n5,6\n", encoding="utf-8")
    result = data_io.read_data(
        path, header="none", names="a,b", skip_rows=1, nrows=2)
    assert list(result.columns) == ["a", "b"]
    assert result["a"].tolist() == [1, 3]


def test_tsv_inference_and_tab_delimiter(tmp_path):
    path = tmp_path / "data.tsv"
    path.write_text("a\tb\n1\t2\n", encoding="utf-8")
    assert data_io.read_data(path)["b"].tolist() == [2]
    path2 = tmp_path / "data.csv"
    path2.write_text("a\tb\n1\t2\n", encoding="utf-8")
    assert data_io.read_data(path2, delimiter="tab")["a"].tolist() == [1]


def test_encoding(tmp_path):
    path = tmp_path / "data.csv"
    path.write_bytes("name\ncafé\n".encode("latin-1"))
    result = data_io.read_data(path, encoding="latin-1")
    assert result["name"].tolist() == ["café"]


def test_json_orients(tmp_path, df):
    for orient in ("records", "columns", "index", "values"):
        path = tmp_path / ("data-%s.json" % orient)
        data_io.write_data(df, path, orient=orient, indent=2)
        result = data_io.read_data(path, orient=orient)
        assert len(result) == 3
    records = tmp_path / "data-records.json"
    assert json.loads(records.read_text(encoding="utf-8"))[0]["id"] == 1


def test_xlsx_round_trip_and_sheet(tmp_path, df):
    pytest.importorskip("openpyxl")
    path = tmp_path / "data.xlsx"
    data_io.write_data(df, path, sheet="Results")
    result = data_io.read_data(path, sheet="Results", columns="id,group")
    assert result["group"].tolist() == ["A", "B", "A"]
    with pytest.raises(ValueError, match="Invalid sheet"):
        data_io.read_data(path, sheet="Missing")


def test_missing_openpyxl_is_clear(tmp_path, df, monkeypatch):
    def boom(format):
        raise ImportError(
            "Format %s requires the optional dependency openpyxl" % format)
    monkeypatch.setattr(data_io, "_require_openpyxl", boom)
    with pytest.raises(ImportError, match="openpyxl"):
        data_io.write_data(df, tmp_path / "data.xlsx")


def test_import_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        data_io.read_data(tmp_path / "missing.csv")
    path = tmp_path / "data.csv"
    path.write_text("a\n1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bogus"):
        data_io.read_data(path, bogus=1)
    with pytest.raises(ValueError, match="delimiter"):
        data_io.read_data(path, delimiter=";;")
    with pytest.raises(ValueError, match="dtype"):
        data_io.read_data(path, dtype="a:complex")
    with pytest.raises(ValueError, match="Unknown column"):
        data_io.read_data(path, columns="nope")
    with pytest.raises(ValueError, match="XLS"):
        data_io.read_data(tmp_path / "old.xls")
    with pytest.raises(ValueError, match="format"):
        data_io.read_data(tmp_path / "data.parquet")


def test_csv_export_options_and_overwrite(tmp_path, df):
    path = tmp_path / "out.csv"
    data_io.write_data(df, path, na_rep="NA")
    text = path.read_text(encoding="utf-8")
    assert "NA" in text and not text.startswith(",")
    with pytest.raises(FileExistsError):
        data_io.write_data(df, path)
    data_io.write_data(df, path, overwrite=True, index=True)
    assert path.read_text(encoding="utf-8").startswith(",id")


def test_export_failure_preserves_destination(tmp_path, df, monkeypatch):
    path = tmp_path / "out.csv"
    path.write_text("original\n", encoding="utf-8")

    def boom(self, *args, **kwargs):
        raise RuntimeError("write failed")
    monkeypatch.setattr(pd.DataFrame, "to_csv", boom)
    with pytest.raises(RuntimeError, match="write failed"):
        data_io.write_data(df, path, overwrite=True)
    assert path.read_text(encoding="utf-8") == "original\n"
    assert list(tmp_path.iterdir()) == [path]


def test_export_validation(tmp_path, df):
    with pytest.raises(TypeError):
        data_io.write_data([1, 2], tmp_path / "out.csv")
    with pytest.raises(ValueError, match="bogus"):
        data_io.write_data(df, tmp_path / "out.csv", bogus=1)
    with pytest.raises(FileNotFoundError):
        data_io.write_data(df, tmp_path / "nope" / "out.csv")


# --- command integration ---------------------------------------------------

@pytest.fixture
def shell(df):
    sipy = pytest.importorskip("sipy")
    instance = sipy.SiPy_Shell.__new__(sipy.SiPy_Shell)
    instance.data = {"patients": df}
    return instance


def test_legacy_read_and_let_csv(shell, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "in.csv"
    source.write_text("a,b\n1,2\n", encoding="utf-8")
    result = shell.do_read(["csv", "loaded", "from", str(source)], {})
    assert result == "Read CSV: %s into loaded" % source
    assert shell.data["loaded"]["a"].tolist() == [1]
    shell.do_let(["patients", "csv", "legacy.csv"], {})
    shell.do_let(["patients", "csv", "legacy.csv"], {})  # overwrites
    assert (tmp_path / "legacy.csv").is_file()


def test_read_options_and_json_command(shell, tmp_path):
    source = tmp_path / "in.csv"
    source.write_text("id;age\n1;30\n", encoding="utf-8")
    shell.do_read(["csv", "loaded", "from", str(source)],
                  {"delimiter": ";", "dtype": "id:int"})
    assert shell.data["loaded"]["age"].tolist() == [30]
    json_path = tmp_path / "in.json"
    json_path.write_text('[{"id": 7}]', encoding="utf-8")
    shell.do_read(["json", "from_json", "from", str(json_path)], {})
    assert shell.data["from_json"]["id"].tolist() == [7]
    with pytest.raises(ValueError, match="extra operand"):
        shell.do_read(["csv", "x", "from", str(source), "extra"], {})


def test_write_command_overwrite_protection(shell, tmp_path):
    destination = tmp_path / "out.json"
    result = shell.do_write(
        ["patients", "json", str(destination)], {"indent": "2"})
    assert "written as JSON" in result
    with pytest.raises(FileExistsError):
        shell.do_write(["patients", "json", str(destination)], {})
    shell.do_write(["patients", "json", str(destination)],
                   {"overwrite": "true"})
    with pytest.raises(ValueError, match="Unknown variable"):
        shell.do_write(["missing", "csv", str(tmp_path / "x.csv")], {})


def test_import_option_interactions(tmp_path):
    headerless = tmp_path / "headerless.csv"
    headerless.write_text("1,30\n2,40\n", encoding="utf-8")
    result = data_io.read_data(
        headerless, header="none", names="id,age", columns="age")
    assert result["age"].tolist() == [30, 40]
    with pytest.raises(ValueError, match="cannot be combined"):
        data_io.read_data(headerless, header=0, names="id,age")
    with pytest.raises(ValueError, match="not in names"):
        data_io.read_data(
            headerless, header="none", names="id,age", columns="nope")
    headed = tmp_path / "headed.csv"
    headed.write_text("id,age\n1,30\n", encoding="utf-8")
    with pytest.raises(ValueError, match="dtype.*unknown"):
        data_io.read_data(headed, dtype="nope:int")
    with pytest.raises(ValueError, match="parse_dates.*unknown"):
        data_io.read_data(headed, parse_dates="nope")


def test_unknown_read_format_command(shell, tmp_path):
    with pytest.raises(ValueError, match="Unsupported import format: parquet"):
        shell.do_read(["parquet", "x", "from", str(tmp_path / "x.parquet")], {})
