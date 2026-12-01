"""Exit codes and the errors that map onto them.

The exit-code table is the one place a command's result code comes from (0.1.0:D0010). Every error
protonotary raises on purpose derives from `ProtonotaryError` and carries its code, so a script
calling protonotary can tell a misconfiguration from a finding.
"""

import re
from enum import IntEnum

from pydantic import BaseModel, ValidationError


class ExitCode(IntEnum):
    """Result codes of every protonotary command; meanings in `EXIT_CODE_MEANINGS`."""

    SUCCESS = 0
    CONFIG = 1
    INPUT = 2
    DRIFT = 3
    DEGRADED = 4
    LINT = 5
    INTERNAL = 6
    BLOCKED = 7


EXIT_CODE_MEANINGS: dict[ExitCode, str] = {
    ExitCode.SUCCESS: "Success",
    ExitCode.CONFIG: (
        "Configuration error, including `builtin.none` under `lint` and command-line misuse"
    ),
    ExitCode.INPUT: "Input invalid: duplicate IDs, dangling refs, a record failing its model",
    ExitCode.DRIFT: "`--check` found drift",
    ExitCode.DEGRADED: "`--strict` found degradations",
    ExitCode.LINT: "The linter reported problems",
    ExitCode.INTERNAL: "Internal error, including an I/O failure while writing",
    ExitCode.BLOCKED: (
        "Write blocked, nothing written: the write lock is held, an interrupted write awaits "
        "`recover`, or a file changed since it was planned"
    ),
}
"""Meaning of each exit code. Enum members carry no docstrings at runtime, so the table lives
here, in the one place every help text reads it from."""

EXIT_CODE_HELP = "\n".join(
    f"{code.value}  {EXIT_CODE_MEANINGS[code]}" for code in ExitCode
)
"""The exit-code table as plain text, for command help."""


class ProtonotaryError(Exception):
    """An expected failure; `code` is the exit code it maps onto."""

    code: ExitCode = ExitCode.INTERNAL


class ResultCode(ProtonotaryError):
    """Ends a command with a code from the table, its output already written.

    Commands use it instead of `SystemExit`, so a `SystemExit` with the parser's usage code
    can only mean command-line misuse.
    """

    def __init__(self, code: ExitCode) -> None:
        super().__init__("")
        self.code = code


class ConfigError(ProtonotaryError):
    """The configuration, a provider or the command line is wrong."""

    code = ExitCode.CONFIG


class WriteBlocked(ProtonotaryError):
    """A write was refused before a byte was written (0.1.0:S0012): another writer holds the
    write lock, an interrupted transaction awaits `recover`, or a target changed since it was
    planned."""

    code = ExitCode.BLOCKED


class WriteFailed(ProtonotaryError):
    """An I/O failure while applying a change set; the message says whether the project is
    unchanged or names `protonotary recover` (0.1.0:S0012)."""

    code = ExitCode.INTERNAL


class InputError(ProtonotaryError):
    """Record data is invalid."""

    code = ExitCode.INPUT

    @classmethod
    def from_validation(
        cls, error: ValidationError, model: type[BaseModel] | str, *, prefix: str = ""
    ) -> "InputError":
        """List every violation of a validation error, one per line."""
        name = model if isinstance(model, str) else model.__name__
        return cls("\n".join([f"Invalid {name} input:", *violations(error, prefix)]))


def violations(error: ValidationError, prefix: str = "") -> list[str]:
    """One `- location: message` line per violation of a validation error; lines that read
    the same once union members are left out of the location are given once."""
    lines: list[str] = []
    for detail in error.errors():
        location = location_text(detail["loc"], prefix)
        message = detail["msg"].removeprefix("Value error, ")
        line = f"- {location}: {message}" if location else f"- {message}"
        if line not in lines:
            lines.append(line)
    return lines


_SCHEMA_TAG = re.compile(r".*[\[(].*|constrained-\w+")
"""How Pydantic names a union member in an error location (`function-after[...]`,
`dict[str,...]`, `constrained-str`). A data key shaped like that is left out too, a small
price for readable locations."""


def location_text(loc: tuple[int | str, ...], prefix: str = "") -> str:
    """Dotted location with list indexes in brackets, e.g. `decisions.records[2].title`.
    The union members Pydantic inserts are left out: they name its internals, not the data.
    """
    text = "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}"
        for part in loc
        if isinstance(part, int) or not _SCHEMA_TAG.fullmatch(part)
    )
    return (prefix + text).lstrip(".")


def not_utf8(source: object, exc: UnicodeDecodeError) -> str:
    """The message for a file that is not UTF-8 text; `source` names it."""
    return (
        f"{source}: not UTF-8 text (byte {exc.object[exc.start]:#04x} at offset {exc.start}); "
        "save it as UTF-8"
    )
