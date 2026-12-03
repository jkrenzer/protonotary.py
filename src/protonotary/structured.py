"""The structured mode of the command line (0.1.0:S0014).

`--json-output` prints one JSON envelope instead of text: the command's result model, the
messages text mode prints on stderr, the project's write state and the error. `--json-input`
reads the command and its arguments as one JSON request instead of the command line. Both are
global options; `protonotary.cli.main` takes them off the command line before the parser sees it,
so that a usage error in the rest still ends up in the envelope.

This module holds what the mode needs besides the commands themselves: the run's collected
result and messages, the request models and their translation into a command line, the state
block and the envelope. Provisional until 0.1.0.
"""

import contextlib
import io
import json
import sys
from collections.abc import Collection, Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .errors import (
    EXIT_CODE_MEANINGS,
    ConfigError,
    ExitCode,
    ProtonotaryError,
    violations,
)
from .project import Project
from .results import (
    ErrorInfo,
    LockHolder,
    Message,
    ProjectState,
    Result,
    TransactionInfo,
)
from .write import Pipeline
from .write.proposals import Proposals

JSON_OUTPUT = "--json-output"
JSON_INPUT = "--json-input"

_VALUED = ("--data", "--set")
"""Global options that take a value as the next word."""


@dataclass
class Run:
    """One structured run: what the command delivered, gathered for the envelope."""

    json_output: bool
    json_input: str | None
    """Where the request comes from: `-` for stdin, else a file; `None` without a request."""

    command: str | None = None
    result: Result | None = None
    messages: list[Message] = field(default_factory=list)
    project: Project | None = None
    """The project the command loaded; the state block is read from it."""
    error: ErrorInfo | None = None
    record: Any = None
    """The request's inline record, read where the command line says `-`."""


_RUN: ContextVar[Run | None] = ContextVar("protonotary_structured_run", default=None)


def current() -> Run | None:
    """The structured run in progress, if any."""
    return _RUN.get()


def collecting() -> Run | None:
    """The run in progress if it prints an envelope: commands then hand their results and
    messages to it instead of printing them."""
    run = _RUN.get()
    return run if run is not None and run.json_output else None


@contextlib.contextmanager
def running(run: Run) -> Iterator[Run]:
    """Make `run` the run in progress."""
    token = _RUN.set(run)
    try:
        yield run
    finally:
        _RUN.reset(token)


# The command line


@dataclass(frozen=True)
class Scan:
    """The command line with the structured mode's options taken off."""

    json_output: bool
    json_input: str | None
    options: list[str]
    """The other global options, before the command."""
    rest: list[str]
    """The command and everything after it."""

    @property
    def structured(self) -> bool:
        return self.json_output or self.json_input is not None

    @property
    def argv(self) -> list[str]:
        return [*self.options, *self.rest]


def scan(argv: list[str], commands: Collection[str]) -> Scan:
    """Find `--json-output` and `--json-input [FILE]` among the global options, the words
    before the command. `--json-input` takes the next word as its file unless it is an option
    or a command name; `-` is stdin, also when no file is named."""
    output, source, options = False, None, []
    i = 0
    while i < len(argv):
        word = argv[i]
        following = argv[i + 1] if i + 1 < len(argv) else None
        if word == JSON_OUTPUT:
            output = True
        elif word == JSON_INPUT:
            source = "-"
            if following is not None and following not in commands:
                if following == "-" or not following.startswith("-"):
                    source = following
                    i += 1
        elif word.startswith(JSON_INPUT + "="):
            source = word.partition("=")[2] or "-"
        elif word in _VALUED:
            end = i + 2
            options.extend(argv[i:end])
            i += 1
        elif word.startswith("-") and word not in ("-", "--"):
            options.append(word)
        else:
            break
        i += 1
    rest = argv[i:]
    return Scan(output, source, options, rest)


# Requests


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RequestOptions(_Strict):
    """Global options of a request."""

    data: str | None = Field(default=None, description="As `--data`.")
    set: dict[str, Any] = Field(
        default_factory=dict,
        description="As `--set`, one entry per setting: dotted key, plain value.",
    )
    verbose: bool = Field(default=False, description="As `--verbose`.")


class Request(_Strict):
    """What `--json-input` reads (0.1.0:S0014)."""

    v: Literal[1] = Field(description="The request's format version.")
    command: str = Field(
        description="The command, as on the command line, or `version`."
    )
    args: dict[str, Any] = Field(
        default_factory=dict,
        description="The command's arguments and options by name; `record` carries a record "
        "inline.",
    )
    options: RequestOptions = Field(default_factory=RequestOptions)


class CommandArgs(_Strict):
    """A command's arguments; `POSITIONALS` and `OPTIONS` say how they go on the command line."""

    POSITIONALS: ClassVar[tuple[str, ...]] = ()
    OPTIONS: ClassVar[dict[str, str]] = {}

    def argv(self) -> list[str]:
        """The command line after the command's name; `record` becomes `-`, read from the run."""
        words: list[str] = []
        for name, flag in self.OPTIONS.items():
            value = getattr(self, name)
            if value is True:
                words.append(flag)
            elif isinstance(value, list):
                for item in value:
                    words.extend([flag, item])
            elif isinstance(value, str):
                words.extend([flag, value])
        positionals: list[str] = []
        missing: str | None = None
        for name in self.POSITIONALS:
            value = getattr(self, name)
            if value is None or value == []:
                missing = missing or name
                continue
            if missing is not None:
                raise ConfigError(f"invalid request: args.{name} needs args.{missing}")
            if name == "record":
                positionals.append("-")
            elif isinstance(value, list):
                positionals.extend(value)
            else:
                positionals.append(value)
        return [*words, "--", *positionals] if positionals else words


Record = dict[str, Any]


class RenderArgs(CommandArgs):
    POSITIONALS = ("kind", "record")
    OPTIONS = {"lint": "--lint"}
    kind: str
    record: Record
    lint: bool = False


class LintArgs(CommandArgs):
    POSITIONALS = ("kind", "record")
    OPTIONS = {"files": "--files"}
    kind: str | None = None
    record: Record | None = None
    files: list[str] | None = None


class SchemaArgs(CommandArgs):
    POSITIONALS = ("name",)
    name: str


class HashArgs(CommandArgs):
    POSITIONALS = ("ids",)
    ids: list[str] = Field(default_factory=list)


class BuildArgs(CommandArgs):
    OPTIONS = {"check": "--check", "strict": "--strict", "quiet": "--quiet"}
    check: bool = False
    strict: bool = False
    quiet: bool = False


class ProposeArgs(CommandArgs):
    POSITIONALS = ("kind", "record")
    OPTIONS = {"delete": "--delete"}
    kind: str | None = None
    record: Record | None = None
    delete: str | None = None


class ProposalsArgs(CommandArgs):
    OPTIONS = {"show": "--show", "discard": "--discard", "check": "--check"}
    show: str | None = None
    discard: str | None = None
    check: bool = False


class ApplyArgs(CommandArgs):
    POSITIONALS = ("id",)
    OPTIONS = {"check": "--check"}
    id: str | None = None
    check: bool = False


class RecoverArgs(CommandArgs):
    OPTIONS = {"check": "--check", "break_lock": "--break-lock"}
    check: bool = False
    break_lock: bool = False


class NoArgs(CommandArgs):
    pass


class ExplainArgs(CommandArgs):
    POSITIONALS = ("id",)
    id: str


REQUEST_ARGS: dict[str, type[CommandArgs]] = {
    "render": RenderArgs,
    "lint": LintArgs,
    "schema": SchemaArgs,
    "hash": HashArgs,
    "build": BuildArgs,
    "propose": ProposeArgs,
    "proposals": ProposalsArgs,
    "apply": ApplyArgs,
    "recover": RecoverArgs,
    "providers": NoArgs,
    "explain": ExplainArgs,
    "doctor": NoArgs,
    "version": NoArgs,
}
"""The arguments of each command a request can name, by the names of the command line
(0.1.0:S0013 gives its tools the same names)."""

SERVE_REFUSED = (
    "serve speaks MCP on stdout; it takes neither --json-output nor --json-input"
)


def _read_request(source: str) -> Request:
    name = "stdin" if source == "-" else source
    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text("utf-8")
    except OSError as exc:
        raise ConfigError(f"{JSON_INPUT} {name}: {exc.strerror or exc}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{JSON_INPUT} {name}: not UTF-8 text") from exc
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise ConfigError(f"invalid request from {name}: not JSON: {exc}") from exc
    try:
        return Request.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(
            "\n".join([f"invalid request from {name}:", *violations(exc)])
        ) from exc


def prepare(run: Run, found: Scan, commands: Collection[str]) -> list[str]:
    """The command line to run: the scanned one, or the request's in its place. A request
    together with a command on the command line, an invalid request or an unknown command is
    a usage error (exit 1); so is `serve` in either mode."""
    if found.rest and found.rest[0] in commands:
        run.command = found.rest[0]
    if found.rest[:1] == ["serve"]:
        run.command = "serve"
        raise ConfigError(SERVE_REFUSED)
    if run.json_input is None:
        return found.argv
    if found.rest:
        raise ConfigError(
            f"{JSON_INPUT}: the request names the command; got {' '.join(found.rest)} on "
            "the command line as well"
        )
    request = _read_request(run.json_input)
    run.command = request.command
    if request.command == "serve":
        raise ConfigError(SERVE_REFUSED)
    model = REQUEST_ARGS.get(request.command)
    if model is None:
        raise ConfigError(
            f"invalid request: unknown command {request.command!r}; one of "
            + ", ".join(sorted(REQUEST_ARGS))
        )
    try:
        args = model.model_validate(request.args)
    except ValidationError as exc:
        raise ConfigError(
            "\n".join(["invalid request:", *violations(exc, prefix="args")])
        ) from exc
    run.record = getattr(args, "record", None)
    options = list(found.options)
    given = request.options
    if given.data is not None:
        if any(w == "--data" or w.startswith("--data=") for w in found.options):
            raise ConfigError(
                "invalid request: options.data and --data on the command line"
            )
        options.extend(["--data", given.data])
    for key, value in given.set.items():
        options.extend(["--set", f"{key}={json.dumps(value, ensure_ascii=False)}"])
    if given.verbose:
        options.append("--verbose")
    if request.command == "version":
        return [*options, "--version"]
    return [*options, request.command, *args.argv()]


# Output


@contextlib.contextmanager
def captured(run: Run) -> Iterator[None]:
    """Keep stdout and stderr off the terminal while the command runs; whatever reaches
    them anyway (a linter's own prints, help text) becomes a message."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            yield
    finally:
        for code, stream in (("stdout", out), ("stderr", err)):
            text = stream.getvalue()
            if text:
                run.messages.append(
                    Message(level="info", code=code, text=text.removesuffix("\n"))
                )


def state(project: Project | None) -> ProjectState | None:
    """The project's write state; null when no project loaded or its state tree cannot be
    read."""
    if project is None:
        return None
    pipeline = Pipeline(project.root, project.state_dir)
    try:
        incomplete = pipeline.incomplete()
        holder = pipeline.holder()
        pending = len(Proposals(pipeline).ids())
    except (OSError, ProtonotaryError):
        return None
    return ProjectState(
        incomplete_transactions=[
            TransactionInfo(tx=i.tx, state=i.state, started=i.started or None)
            for i in incomplete
        ],
        write_lock=(
            None
            if holder is None
            else LockHolder(
                **{k: v for k, v in holder.items() if k in LockHolder.model_fields}
            )
        ),
        pending_proposals=pending,
    )


def exit_name(code: int) -> str:
    """The exit code's name in lower case."""
    try:
        return ExitCode(code).name.lower()
    except ValueError:
        return f"exit_{code}"


def _meaning(code: int) -> str:
    try:
        return EXIT_CODE_MEANINGS[ExitCode(code)]
    except ValueError:
        return f"exit code {code}"


def fail(run: Run, exc: ProtonotaryError) -> None:
    """Record an error the command raised."""
    run.error = ErrorInfo(
        exit=int(exc.code), name=exc.name, message=str(exc), details=dict(exc.details)
    )


def envelope(run: Run, code: int) -> dict[str, Any]:
    """The envelope of a finished run, as JSON data."""
    error = None
    if code:
        error = run.error or ErrorInfo(
            exit=code,
            name=exit_name(code),
            message=_meaning(code),
        )
    found = state(run.project)
    return {
        "v": 1,
        "command": run.command,
        "exit": code,
        "name": exit_name(code),
        "result": run.result.model_dump(mode="json") if run.result else None,
        "messages": [m.model_dump(mode="json") for m in run.messages],
        "state": found.model_dump(mode="json") if found else None,
        "error": error.model_dump(mode="json") if error else None,
    }


def write_envelope(document: dict[str, Any]) -> None:
    """Print the envelope on stdout: UTF-8, one line, LF."""
    text = json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"
    stream = sys.stdout
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(text)
    else:
        stream.flush()
        buffer.write(text.encode("utf-8"))
    stream.flush()


__all__ = [
    "Request",
    "RequestOptions",
    "Run",
    "Scan",
    "current",
    "envelope",
    "prepare",
    "scan",
    "state",
]
