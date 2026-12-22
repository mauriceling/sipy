"""Tokenization, argument parsing and execution errors for SiPy commands."""


class SiPyInterpreterError(Exception):
    """Base class for errors raised by SiPy command interpretation."""


class CommandParseError(SiPyInterpreterError, ValueError):
    """Raised when a SiPy command statement does not match the command grammar."""


class UnknownCommandError(SiPyInterpreterError):
    """Raised when a command operator is not recognized by SiPy."""


class CommandExecutionError(SiPyInterpreterError):
    """Raised when a recognized command fails during execution."""


class TerminationRequest(Exception):
    """Signal that the current SiPy session or script should terminate.

    This is deliberately not a SiPyInterpreterError: termination is a
    control-flow request for the hosting frontend, not a command failure.
    """


_TERMINATION_COMMANDS = {"exit", "quit", "exit()", "quit()"}


def is_termination_command(statement) -> bool:
    """Return whether a statement is a recognised termination command."""
    if not isinstance(statement, str):
        return False
    normalized = statement.strip().lower()
    if normalized.endswith(";"):
        normalized = normalized[:-1].rstrip()
    return normalized in _TERMINATION_COMMANDS


def _tokenize(statement: str) -> list[str]:
    """Split a command into raw argument tokens, retaining quotation syntax."""
    tokens: list[str] = []
    current: list[str] = []
    quote: str | None = None
    index = 0

    while index < len(statement):
        character = statement[index]

        if quote is not None:
            current.append(character)
            if character == "\\" and index + 1 < len(statement):
                next_character = statement[index + 1]
                if next_character in (quote, "\\"):
                    current.append(next_character)
                    index += 2
                    continue
            elif character == quote:
                quote = None
        elif character in ("'", '"'):
            quote = character
            current.append(character)
        elif character.isspace():
            if current:
                tokens.append("".join(current))
                current = []
        else:
            current.append(character)

        index += 1

    if quote is not None:
        raise CommandParseError("Unmatched %s quotation mark" % quote)
    if current:
        tokens.append("".join(current))

    return tokens


def _first_unquoted_equals(token: str) -> int | None:
    """Return the index of the first equals sign outside quotation marks."""
    quote: str | None = None
    index = 0

    while index < len(token):
        character = token[index]
        if quote is not None:
            if character == "\\" and index + 1 < len(token):
                if token[index + 1] in (quote, "\\"):
                    index += 2
                    continue
            elif character == quote:
                quote = None
        elif character in ("'", '"'):
            quote = character
        elif character == "=":
            return index
        index += 1

    return None


def _decode_quoted_value(value: str) -> str:
    """Validate and decode a complete quoted value."""
    quote = value[0]
    decoded: list[str] = []
    index = 1

    while index < len(value):
        character = value[index]
        if character == "\\" and index + 1 < len(value):
            next_character = value[index + 1]
            if next_character in (quote, "\\"):
                decoded.append(next_character)
                index += 2
                continue
            decoded.append("\\")
        elif character == quote:
            if index != len(value) - 1:
                raise CommandParseError("Quoted value must occupy the complete argument value")
            return "".join(decoded)
        else:
            decoded.append(character)
        index += 1

    raise CommandParseError("Unmatched %s quotation mark" % quote)


def _parse_argument(token: str) -> tuple[str, str | None]:
    """Parse a raw token as either a positional value or a keyword pair."""
    equals_index = _first_unquoted_equals(token)

    if equals_index is None:
        if token.startswith(("'", '"')):
            return _decode_quoted_value(token), None
        if "'" in token or '"' in token:
            raise CommandParseError("Quotation marks must enclose the complete argument")
        return token, None

    name = token[:equals_index].strip()
    raw_value = token[equals_index + 1 :].strip()
    if not name:
        raise CommandParseError("Keyword name must not be empty")
    if "'" in name or '"' in name:
        raise CommandParseError("Keyword names must not be quoted")

    if raw_value.startswith(("'", '"')):
        return _decode_quoted_value(raw_value), name
    if "'" in raw_value or '"' in raw_value:
        raise CommandParseError("Quotation marks must enclose the complete keyword value")
    return raw_value, name


def parse_command(statement: str) -> tuple[str, list[str], dict[str, str]]:
    """Parse one SiPy command into its operator, positional arguments and keywords.

    Args:
        statement: A single command statement.

    Returns:
        A tuple containing the lowercase command name, positional argument
        strings, and keyword argument strings.

    Raises:
        CommandParseError: If the statement is empty or violates the command grammar.
    """
    if not isinstance(statement, str):
        raise CommandParseError("Command statement must be a string")

    tokens = _tokenize(statement)
    if not tokens:
        raise CommandParseError("Command statement must not be empty")

    operator = tokens[0]
    if not operator:
        raise CommandParseError("Command name must not be empty")
    if "'" in operator or '"' in operator:
        raise CommandParseError("Command name must be unquoted")

    operands: list[str] = []
    kwargs: dict[str, str] = {}
    for token in tokens[1:]:
        value, keyword_name = _parse_argument(token)
        if keyword_name is None:
            operands.append(value)
            continue
        if keyword_name in kwargs:
            raise CommandParseError("Duplicate keyword argument: %s" % keyword_name)
        kwargs[keyword_name] = value

    return operator.lower(), operands, kwargs
