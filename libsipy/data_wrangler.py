"""!
libsipy (Data Wrangler): Functions to Manipulate Pandas Data Frame and Other Data Structures in SiPy.

Date created: 9th September 2022

License: GNU General Public License version 3 for academic or 
not-for-profit use only.

SiPy package is free software: you can redistribute it and/or 
modify it under the terms of the GNU General Public License as 
published by the Free Software Foundation, either version 3 of the 
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see <http://www.gnu.org/licenses/>.
"""
import os
import sys

import pandas as pd


def _validate_dataframe(df, argument="df"):
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"{argument} must be a pandas DataFrame")
    return df


def _parse_pipe_columns(value, argument):
    if not isinstance(value, str):
        raise TypeError(f"{argument} must be a pipe-delimited string")

    columns = [column.strip() for column in value.split("|")]
    if not columns or any(not column for column in columns):
        raise ValueError(f"{argument} must contain at least one column name")
    return columns


def flatten(nested_list):
    """!
    Function to flatten n-dimensional nested list into 1-dimensional list. For example, [1, 2, 3, [4, 5], [6, 7, [8, 9, [10, 11, 12, [13, 14, [15], [16, 17], 18]]]]] to [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18].

    @param nested_list: Nested list to flatten
    @type nested_list: List
    @rtype: 1-dimensional list.
    """
    if len(nested_list) == 0:
        return nested_list
    if isinstance(nested_list[0], list):
        return flatten(nested_list[0]) + flatten(nested_list[1:])
    return nested_list[:1] + flatten(nested_list[1:])

def df_extract(df, columns="all", rtype="list"):
    """!
    Function to extract column(s) from dataframe into list(s) or a new dataframe.

    The source dataframe is not modified. Column names are case-sensitive.
    The special column specification "all" and the return type are
    case-insensitive, and surrounding whitespace is ignored.

    @param df: dataframe
    @type df: Pandas.dataframe object
    @param columns: "all", one column name, or column names delimited by "|".
    @type columns: String
    @param rtype: "list" or "dataframe". Default = "list". With "list",
        all or multiple columns return a list of column lists and one
        column returns one list. With "dataframe", a new dataframe is
        returned even when one column is selected.
    @type rtype: String
    @rtype: List or Pandas.dataframe, according to rtype.
    @raise TypeError: If df is not a dataframe or columns/rtype is not a string.
    @raise ValueError: If rtype is unsupported or columns is malformed.
    @raise KeyError: If a requested column does not exist.
    """
    _validate_dataframe(df)
    if not isinstance(columns, str):
        raise TypeError("columns must be a string")
    if not isinstance(rtype, str):
        raise TypeError("rtype must be a string")

    normalized_rtype = rtype.strip().lower()
    if normalized_rtype not in {"list", "dataframe"}:
        raise ValueError(
            f"Unsupported rtype: {rtype!r}. Expected 'list' or 'dataframe'"
        )

    if columns.strip().lower() == "all":
        selected_columns = list(df.columns)
        extract_all = True
    else:
        selected_columns = _parse_pipe_columns(columns, "columns")
        if any(column.lower() == "all" for column in selected_columns):
            raise ValueError("'all' cannot be combined with named columns")
        extract_all = False

    missing_columns = [
        column for column in selected_columns if column not in df.columns
    ]
    if missing_columns:
        raise KeyError(missing_columns)

    if normalized_rtype == "dataframe":
        return df.loc[:, selected_columns].copy()

    if extract_all or len(selected_columns) > 1:
        return [df[column].values.tolist() for column in selected_columns]
    return df[selected_columns[0]].values.tolist()

def df_remove(df, columns):
    """!
    Function to remove one or more named columns from a dataframe.

    The source dataframe is not modified. Unlike df_extract(), this
    function has no "all" mode: every column to remove must be named.

    @param df: dataframe
    @type df: Pandas.dataframe object
    @param columns: Column name or names to remove, delimited by "|".
    @type columns: String
    @rtype: New Pandas.dataframe with column(s) removed.
    @raise TypeError: If df is not a dataframe or columns is not a string.
    @raise ValueError: If columns is empty or malformed.
    @raise KeyError: If a requested column does not exist.
    """
    _validate_dataframe(df)
    columns_to_remove = _parse_pipe_columns(columns, "columns")
    return df.drop(columns=columns_to_remove, inplace=False)

def df_add(df, data, column_name):
    """!
    Function to add or replace a column in a dataframe in place.

    This function modifies the supplied dataframe and returns that same
    dataframe object. If column_name already exists, its values are
    replaced using normal Pandas assignment behaviour.

    @param df: dataframe to modify
    @type df: Pandas.dataframe object
    @param data: Data to assign to the column.
    @param column_name: Name of added or replaced column. Surrounding
        whitespace is removed.
    @type column_name: String
    @rtype: The supplied Pandas.dataframe, modified in place.
    @raise TypeError: If df is not a dataframe or column_name is not a string.
    @raise ValueError: If column_name is empty or data cannot be assigned.
    """
    _validate_dataframe(df)
    if not isinstance(column_name, str):
        raise TypeError("column_name must be a string")

    column_name = column_name.strip()
    if not column_name:
        raise ValueError("column_name must not be empty")

    df[column_name] = data
    return df

def df_melt(df, id_vars, var_name, value_name):
    """!
    Function to convert from wide dataframe to long dataframe.

    The source dataframe is not modified.

    @param df: wide dataframe to be converted
    @type df: Pandas.dataframe object
    @param id_vars: Column or columns that should remain unchanged.
    @param var_name: Name for the new column containing variable names.
    @type var_name: String
    @param value_name: Name for the new column containing values.
    @type value_name: String
    @rtype: New Pandas.dataframe in long format.
    @raise TypeError: If df is not a dataframe.
    @raise KeyError: If an id_vars column does not exist.
    """
    _validate_dataframe(df)
    return pd.melt(
        df,
        id_vars=id_vars,
        var_name=var_name,
        value_name=value_name,
    )

def df_pivot(df, columns, values):
    """!
    Function to convert from long dataframe to wide dataframe.

    One or more pivot columns and one or more value columns may be
    requested. Repeated observations for the same pivot-column
    combination are placed on successive rows using sequential
    occurrence numbering. The source dataframe is not modified.

    Output columns are:
    - one pivot column and one value column: the pivot values, preserving
      the existing output structure;
    - multiple pivot columns and one value column: a MultiIndex of the
      pivot-column value combinations;
    - one pivot column and multiple value columns: a MultiIndex of
      (value column, pivot value);
    - multiple pivot and value columns: a MultiIndex of
      (value column, pivot-column value combination).

    @param df: long dataframe to be converted
    @type df: Pandas.dataframe object
    @param columns: Column(s) to set as columns - delimited by "|"
    @type columns: String
    @param values: Column(s) to set as values - delimited by "|"
    @type values: String
    @rtype: New Pandas.dataframe in wide format.
    @raise TypeError: If df is not a dataframe or columns/values is not a string.
    @raise ValueError: If a specification is malformed, a requested column
        is missing or duplicated, or Pandas cannot perform the pivot.
    """
    _validate_dataframe(df)
    pivot_columns = _parse_pipe_columns(columns, "columns")
    value_columns = _parse_pipe_columns(values, "values")

    if len(set(pivot_columns)) != len(pivot_columns):
        raise ValueError("columns must not contain duplicate column names")
    if len(set(value_columns)) != len(value_columns):
        raise ValueError("values must not contain duplicate column names")

    missing_cols = [
        col for col in pivot_columns + value_columns if col not in df.columns
    ]
    if missing_cols:
        raise ValueError(f"Columns not found in dataframe: {missing_cols}")

    try:
        working_df = df.copy()
        sequence_column = "_seq"
        while sequence_column in working_df.columns:
            sequence_column = f"_{sequence_column}"

        working_df[sequence_column] = working_df.groupby(
            pivot_columns,
            sort=False,
        ).cumcount()

        pivot_values = (
            value_columns[0] if len(value_columns) == 1 else value_columns
        )
        pivoted_df = pd.pivot(
            data=working_df,
            index=sequence_column,
            columns=pivot_columns,
            values=pivot_values,
        )
        return pivoted_df.reset_index(drop=True)
    except Exception as e:
        raise ValueError(
            f"Pivot failed: {str(e)}\nCheck that:\n"
            "1. Column names are correct (case sensitive)\n"
            "2. Pivot and value columns are suitable for pivoting\n"
            "3. Data is in correct format\n\n"
            f"DataFrame columns: {list(df.columns)}"
        ) from e

def df_merge(dfA, dfB, on, how='inner'):
    """!
    Function to merge two dataframes.

    Neither source dataframe is modified. A cross join uses Pandas'
    native cross-join support, so existing columns named "_cross_key"
    are preserved as ordinary data columns.

    @param dfA: First dataframe
    @type dfA: Pandas.dataframe object
    @param dfB: Second dataframe
    @type dfB: Pandas.dataframe object
    @param on: Column(s) to merge on, delimited by "|" or supplied as a
        list/tuple of column names. For a cross join, this is ignored and
        may be None.
    @type on: String, list, tuple, or None for a cross join
    @param how: Type of merge to perform ('inner', 'outer', 'left',
        'right', 'cross'). Case and surrounding whitespace are ignored.
    @type how: String
    @rtype: New merged Pandas.dataframe.
    @raise TypeError: If either input is not a dataframe or how is not a string.
    @raise ValueError: If the merge specification is invalid or Pandas
        cannot perform the merge.
    """
    _validate_dataframe(dfA, "dfA")
    _validate_dataframe(dfB, "dfB")
    if not isinstance(how, str):
        raise TypeError("how must be a string")

    normalized_how = how.strip().lower()
    try:
        if normalized_how == "cross":
            return pd.merge(dfA, dfB, how="cross")

        if isinstance(on, str):
            merge_columns = _parse_pipe_columns(on, "on")
        elif isinstance(on, (list, tuple)):
            merge_columns = []
            for column in on:
                if not isinstance(column, str) or not column.strip():
                    raise ValueError("on must contain only non-empty column names")
                merge_columns.append(column.strip())
            if not merge_columns:
                raise ValueError("on must contain at least one column name")
        else:
            raise ValueError(
                "on must be a pipe-delimited string or a list/tuple of "
                "column names for non-cross joins"
            )

        return pd.merge(dfA, dfB, how=normalized_how, on=merge_columns)
    except Exception as e:
        raise ValueError(
            f"Merge failed: {str(e)}\nCheck that:\n"
            "1. Column names are correct (case sensitive)\n"
            "2. For non-cross joins, merge columns must exist in both dataframes\n"
            "3. Data types are compatible\n"
            "4. Valid merge types are: inner, outer, left, right, cross\n\n"
            f"DataFrame A columns: {list(dfA.columns)}\n"
            f"DataFrame B columns: {list(dfB.columns)}"
        ) from e
