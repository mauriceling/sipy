import pytest

from libsipy.interpreter import CommandParseError, parse_command


@pytest.mark.parametrize(
    "statement, expected",
    [
        ("demo", ("demo", [], {})),
        ("demo alpha beta", ("demo", ["alpha", "beta"], {})),
        ("demo first=one second=two", ("demo", [], {"first": "one", "second": "two"})),
        (
            "DeMo alpha first=one beta second=two",
            ("demo", ["alpha", "beta"], {"first": "one", "second": "two"}),
        ),
        ("  DeMo   alpha   key=value   ", ("demo", ["alpha"], {"key": "value"})),
    ],
)
def test_parse_basic_commands(statement, expected):
    assert parse_command(statement) == expected


@pytest.mark.parametrize(
    "statement, expected",
    [
        ('demo "two words"', ("demo", ["two words"], {})),
        ("demo 'two words'", ("demo", ["two words"], {})),
        ('demo key="two words"', ("demo", [], {"key": "two words"})),
        ("demo key='two words'", ("demo", [], {"key": "two words"})),
        ('demo ""', ("demo", [""], {})),
        ('demo name=""', ("demo", [], {"name": ""})),
        ("demo name=''", ("demo", [], {"name": ""})),
        ("demo name=", ("demo", [], {"name": ""})),
    ],
)
def test_parse_quoted_and_empty_values(statement, expected):
    assert parse_command(statement) == expected


@pytest.mark.parametrize(
    "statement, expected",
    [
        ('demo "a=b"', ("demo", ["a=b"], {})),
        ("demo 'a=b'", ("demo", ["a=b"], {})),
        ("demo formula=a=b=c", ("demo", [], {"formula": "a=b=c"})),
        ('demo formula="x = y"', ("demo", [], {"formula": "x = y"})),
        ("demo formula='x = y'", ("demo", [], {"formula": "x = y"})),
        (
            'demo "a=b" formula="x=y"',
            ("demo", ["a=b"], {"formula": "x=y"}),
        ),
    ],
)
def test_parse_equals_in_positional_and_keyword_values(statement, expected):
    assert parse_command(statement) == expected


def test_parse_escaped_double_quotes_inside_double_quoted_value():
    assert parse_command(r'demo text="A \"quoted\" word"') == (
        "demo",
        [],
        {"text": 'A "quoted" word'},
    )


def test_parse_escaped_single_quote_inside_single_quoted_value():
    assert parse_command(r"demo text='It\'s valid'") == (
        "demo",
        [],
        {"text": "It's valid"},
    )


@pytest.mark.parametrize("quote", ['"', "'"])
def test_parse_escaped_backslash_inside_either_quote_type(quote):
    statement = "demo path=%sC:\\\\Users%s" % (quote, quote)

    assert parse_command(statement) == ("demo", [], {"path": r"C:\Users"})


def test_parse_windows_path_with_ordinary_backslashes_inside_quotes():
    statement = r'demo path="C:\Users\analyst\file.csv"'

    assert parse_command(statement) == (
        "demo",
        [],
        {"path": r"C:\Users\analyst\file.csv"},
    )


def test_parse_backslashes_outside_quotes_unchanged():
    statement = r"demo path=C:\Users\analyst\file.csv"

    assert parse_command(statement) == (
        "demo",
        [],
        {"path": r"C:\Users\analyst\file.csv"},
    )


def test_parse_backslash_before_unapproved_escape_character_unchanged():
    assert parse_command(r'demo text="A\qB"') == ("demo", [], {"text": r"A\qB"})


@pytest.mark.parametrize(
    "statement",
    [
        "",
        "   \t  ",
        "'quoted-command' arg",
        '"quoted-command" arg',
        "de\"mo arg",
        "demo 'unfinished",
        'demo "unfinished',
        'demo pre"fixed"post',
        'demo "fixed"post',
        'demo key=pre"fixed"',
        "demo =value",
        "demo key=one key=two",
    ],
)
def test_invalid_command_syntax_raises_parse_error(statement):
    with pytest.raises(CommandParseError):
        parse_command(statement)


def test_parse_error_is_a_value_error():
    assert issubclass(CommandParseError, ValueError)

