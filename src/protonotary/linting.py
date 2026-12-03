"""Built-in linter types (0.1.0:D0008). `builtin.none` is the default.

A linter returns findings only: it never changes a file, its output is findings text, and
nothing of its run enters the lock. Its outcome is a `LintResult` (0.1.0:D0055), defined in
`protonotary.api` beside the `Linter` contract and re-exported here.
"""

import contextlib
import dataclasses
import inspect
import logging
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, ClassVar, Literal

from pydantic import Field, field_validator

from .api import LintContext, Linter, LintResult
from .codeload import load_object
from .errors import ConfigError, InputError

__all__ = ["LintResult", "NoneLinter", "PythonLinter", "ShellLinter"]

_log = logging.getLogger(__name__)


class NoneLinter(Linter):
    """No linter configured: `lint` fails with a configuration error, not a lint finding."""

    def lint(self, paths: Sequence[Path], context: LintContext) -> LintResult:
        del paths, context
        raise ConfigError(
            "No linter set; configure config/protonotary/linter with a linter type"
        )


class ShellLinter(Linter):
    """Runs a command as an argv list, without a shell, in the project root.

    Exit status 0 means no findings; any other status means findings. stdout and stderr are
    the findings text. A command that cannot be started or does not finish in time is a
    configuration error.
    """

    executes: ClassVar[bool] = True

    command: list[str] = Field(
        min_length=1,
        description="The command and its arguments, run without a shell, e.g. "
        "`[pymarkdown, scan]`.",
    )
    input: Literal["paths", "stdin"] = Field(
        default="paths",
        description="`paths`: append the files to check to the command and run it once; "
        "files below the project root are given relative to it. `stdin`: run the command "
        "once per file with the file's content on stdin.",
    )
    timeout: int | None = Field(
        default=None,
        gt=0,
        description="Whole seconds a run may take; unset waits for the command.",
    )

    def lint(self, paths: Sequence[Path], context: LintContext) -> LintResult:
        if not context.allow_execution:
            raise ConfigError(
                "builtin.shell runs an external process, which is not allowed here"
            )
        if self.input == "paths":
            return self._run(
                [*self.command, *(str(_shown(p, context.root)) for p in paths)],
                context.root,
            )
        if not paths:
            raise ConfigError("builtin.shell with input: stdin needs files to check")
        results = [
            (
                path,
                self._run(
                    self.command,
                    context.root,
                    stdin=_read(_absolute(path, context.root)),
                ),
            )
            for path in paths
        ]
        failed = [result.returncode for _, result in results if result.returncode]
        output = "".join(
            (
                f"{_shown(path, context.root)}:\n{result.output}"
                if len(results) > 1
                else result.output
            )
            for path, result in results
            if result.output
        )
        return LintResult(
            problems=bool(failed),
            output=output,
            returncode=failed[-1] if failed else 0,
            linter="builtin.shell",
        )

    def _run(
        self, argv: list[str], root: Path, stdin: bytes | None = None
    ) -> LintResult:
        try:
            done = subprocess.run(
                argv,
                cwd=root,
                input=stdin,
                stdin=None if stdin is not None else subprocess.DEVNULL,
                capture_output=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ConfigError(
                f"builtin.shell: {argv[0]} did not finish within {self.timeout} s"
            ) from exc
        except OSError as exc:
            raise ConfigError(
                f"builtin.shell: cannot run {argv[0]}: {exc.strerror or exc}"
            ) from exc
        output = (done.stdout + done.stderr).decode("utf-8", errors="replace")
        return LintResult(
            problems=done.returncode != 0,
            output=output,
            returncode=done.returncode,
            linter="builtin.shell",
        )


class PythonLinter(Linter):
    """Calls a function or class of the project or an installed package, in-process.

    `callable` is a code reference like every other (`path/to/file.py:name` relative to the
    project root, or `package.module:name`; 0.1.0:D0051). A function is called as
    `check(paths, context, **params)`; a class is instantiated with `params` and the instance
    is called as `instance(paths, context)`. It must return a `LintResult`; it runs without a
    timeout. Nothing is imported before the first run, which execution must be allowed for.
    """

    executes: ClassVar[bool] = True

    callable: str = Field(
        description="The function or class to call: `path/to/file.py:name` or "
        "`package.module:name`.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Keyword arguments for the function, or for the class's constructor.",
    )

    @field_validator("callable")
    @classmethod
    def _reference_form(cls, value: str) -> str:
        module_part, _, name = value.rpartition(":")
        if not module_part or not name:
            raise ValueError(
                "must be written path/to/file.py:name or package.module:name"
            )
        return value

    def lint(self, paths: Sequence[Path], context: LintContext) -> LintResult:
        if not context.allow_execution:
            raise ConfigError(
                "builtin.python runs project code, which is not allowed here"
            )
        check = self._bound(context.root)
        result = self._call(lambda: check(list(paths), context), "failed")
        if not isinstance(result, LintResult):
            raise ConfigError(
                f"builtin.python: {self.callable} returned {type(result).__name__}, "
                "not a protonotary.api.LintResult"
            )
        if result.linter is None:
            result = dataclasses.replace(result, linter="builtin.python")
        return result

    def _bound(self, root: Path) -> Callable[[list[Path], LintContext], Any]:
        """The configured object as `check(paths, context)`: imported (a load failure is a
        configuration error naming the callable), a class instantiated with `params`."""
        try:
            with contextlib.redirect_stdout(sys.stderr):  # a module's import prints too
                loaded = load_object(
                    root, self.callable, f"builtin.python {self.callable}"
                )
        except SystemExit as exc:  # the rest of the import's failures are ConfigErrors
            raise ConfigError(
                f"builtin.python: {self.callable} failed to load: SystemExit: {exc}"
            ) from exc
        target = loaded.obj
        if inspect.isclass(target):
            instance = self._call(lambda: target(**self.params), "could not be created")
            if not callable(instance):
                raise ConfigError(
                    f"builtin.python: {self.callable} instances are not callable"
                )
            return instance
        if not callable(target):
            raise ConfigError(
                f"builtin.python: {self.callable} is not a function or class"
            )
        return lambda paths, context: target(paths, context, **self.params)

    def _call(self, run: Callable[[], Any], failure: str) -> Any:
        """Run consumer code: whatever it raises, `SystemExit` included, is a configuration
        error with its message (0.1.0:D0010), the traceback logged for `-v`. What the code
        prints goes to stderr, so stdout carries results only (0.1.0:D0048)."""
        try:
            with contextlib.redirect_stdout(sys.stderr):
                return run()
        except (Exception, SystemExit) as exc:  # pylint: disable=broad-exception-caught
            _log.debug("builtin.python: %s %s", self.callable, failure, exc_info=True)
            raise ConfigError(
                f"builtin.python: {self.callable} {failure}: {type(exc).__name__}: {exc}"
            ) from exc


def _shown(path: Path, root: Path) -> Path:
    """`path` relative to the project root where it lies below it, else absolute; the
    linter runs in the root, so either form names the same file."""
    absolute = _absolute(path, root)
    try:
        return absolute.relative_to(root.resolve())
    except ValueError:
        return absolute


def _absolute(path: Path, root: Path) -> Path:
    """`path` resolved; a relative path, which the contract does not allow, against the root."""
    return (root / path).resolve()


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}") from exc
