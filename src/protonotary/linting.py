"""Built-in linter types (0.1.0:D0008). `builtin.none` is the default.

A linter returns findings only: it never changes a file, its output is findings text, and
nothing of its run enters the lock.
"""

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import Field

from .api import LintContext, Linter, LintResult
from .errors import ConfigError, InputError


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
            problems=done.returncode != 0, output=output, returncode=done.returncode
        )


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
