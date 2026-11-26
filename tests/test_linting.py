"""The `builtin.shell` linter, `lint` and `render --lint` (0.1.0:D0008, 0.1.0:R0018)."""

import sys
from pathlib import Path

import pytest

from chancellor.api import LintContext
from chancellor.builtin.jkrenzer import models
from chancellor.errors import ConfigError, ExitCode
from chancellor.linting import ShellLinter
from chancellor.yamlio import dump

from .conftest import edit
from .test_models import INPUTS

# Reports "TODO" in the files named on its command line, or in stdin without arguments; prints
# the names it was given, so a test can see what the command received.
CHECKER = """
import pathlib, sys

texts = {name: pathlib.Path(name).read_text("utf-8") for name in sys.argv[1:]}
if not texts:
    texts = {"-": sys.stdin.read()}
print("args:", " ".join(pathlib.Path(n).name for n in sys.argv[1:]) or "-")
bad = [name for name, text in texts.items() if "TODO" in text]
for name in bad:
    print(f"{pathlib.Path(name).name}: TODO found", file=sys.stderr)
sys.exit(3 if bad else 0)
"""


@pytest.fixture(name="checker")
def checker_fixture(project_dir: Path) -> list[str]:
    (project_dir / "checker.py").write_text(CHECKER, "utf-8")
    return [sys.executable, "checker.py"]


def use_linter(project_dir: Path, **arguments) -> None:
    edit(
        project_dir / "chancellor.yaml",
        lambda d: d["config"]["chancellor"].update(
            linter={"type": "builtin.shell", **arguments}
        ),
    )


def test_paths_are_appended(project_dir: Path, checker: list[str]) -> None:
    (project_dir / "good.md").write_text("fine\n", "utf-8")
    (project_dir / "bad.md").write_text("TODO\n", "utf-8")
    linter = ShellLinter(command=checker)
    context = LintContext(root=project_dir)
    result = linter.lint([project_dir / "good.md"], context)
    assert not result.problems and result.output == "args: good.md\n"
    result = linter.lint([Path("good.md"), project_dir / "bad.md"], context)
    assert result.problems and result.returncode == 3
    assert result.output == "args: good.md bad.md\nbad.md: TODO found\n"


def test_without_paths_the_command_decides(
    project_dir: Path, checker: list[str]
) -> None:
    result = ShellLinter(command=checker).lint([], LintContext(root=project_dir))
    assert not result.problems and result.output == "args: -\n"  # empty stdin


def test_stdin_runs_once_per_file(project_dir: Path, checker: list[str]) -> None:
    (project_dir / "good.md").write_text("fine\n", "utf-8")
    (project_dir / "bad.md").write_text("TODO\n", "utf-8")
    linter = ShellLinter(command=checker, input="stdin")
    context = LintContext(root=project_dir)
    result = linter.lint([project_dir / "bad.md"], context)
    assert result.problems and result.output == "args: -\n-: TODO found\n"
    result = linter.lint([project_dir / "good.md", project_dir / "bad.md"], context)
    assert result.problems
    assert result.output == "good.md:\nargs: -\nbad.md:\nargs: -\n-: TODO found\n"
    with pytest.raises(ConfigError, match="needs files to check"):
        linter.lint([], context)


def test_lint_prints_findings_only(cli, project_dir: Path, checker: list[str]) -> None:
    """`lint` renders like `render`; stdout carries the findings and nothing else."""
    use_linter(project_dir, command=checker)
    before = sorted(project_dir.rglob("*"))
    decision = dump(INPUTS[models.Decision])
    code, out, err = cli("lint", "adr", "-", stdin=decision)
    assert code == 0 and out == ""
    assert err == "args: D0001-full-title.md\n"  # a clean run's output is no finding
    code, out, err = cli(
        "lint", "adr", "-", stdin=decision.replace("Full Title", "TODO")
    )
    assert code == ExitCode.LINT and not err
    assert out == "args: D0001-todo.md\nD0001-todo.md: TODO found\n"
    assert sorted(project_dir.rglob("*")) == before


def test_lint_with_stdin_input(cli, project_dir: Path, checker: list[str]) -> None:
    use_linter(project_dir, command=checker, input="stdin")
    decision = dump(INPUTS[models.Decision]).replace("Full Title", "TODO")
    code, out, _ = cli("lint", "adr", "-", stdin=decision)
    assert code == ExitCode.LINT and out == "args: -\n-: TODO found\n"


def test_no_shell(tmp_path: Path) -> None:
    """Shell syntax in the command reaches the program literally."""
    linter = ShellLinter(
        command=[sys.executable, "-c", "import sys; print(sys.argv[1:])", "$HOME;", "*"]
    )
    result = linter.lint([], LintContext(root=tmp_path))
    assert not result.problems and result.output.strip() == "['$HOME;', '*']"


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"command": ["chancellor-no-such-program"]}, "cannot run chancellor-no-such"),
        (
            {
                "command": [sys.executable, "-c", "import time; time.sleep(9)"],
                "timeout": 1,
            },
            "did not finish within 1 s",
        ),
        ({"command": []}, "Invalid arguments for linter builtin.shell"),
    ],
)
def test_run_failures_are_configuration_errors(
    cli, project_dir: Path, arguments: dict, message: str
) -> None:
    use_linter(project_dir, **arguments)
    code, out, err = cli("lint", "adr", "-", stdin=dump(INPUTS[models.Decision]))
    assert code == ExitCode.CONFIG and message in err and not out


@pytest.mark.parametrize("timeout", [0.2, 2.0])
def test_float_timeout_is_a_configuration_error(
    cli, project_dir: Path, checker: list[str], timeout: float
) -> None:
    """Canonical digests refuse floats (0.1.0:S0003): exit 1 naming the key, not exit 6."""
    use_linter(project_dir, command=checker, timeout=timeout)
    code, _, err = cli("lint", "adr", "-", stdin=dump(INPUTS[models.Decision]))
    assert code == ExitCode.CONFIG
    assert (
        "config.chancellor" in err and "linter.timeout: floats are not allowed" in err
    )


def test_refused_where_execution_is_not_allowed(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not allowed"):
        ShellLinter(command=["true"]).lint(
            [], LintContext(tmp_path, allow_execution=False)
        )


def test_render_lint(cli, project_dir: Path, checker: list[str]) -> None:
    """A safeguard: the document only if it lints clean, else nothing on stdout, exit 5."""
    use_linter(project_dir, command=checker)
    before = sorted(project_dir.rglob("*"))
    decision = dump(INPUTS[models.Decision])
    code, out, err = cli("render", "adr", "-", "--lint", stdin=decision)
    assert code == 0 and out.startswith("---\ntitle: Full Title\n")
    assert err == "args: D0001-full-title.md\n"  # a file named like the document
    assert out == cli("render", "adr", "-", stdin=decision)[1]
    code, out, err = cli(
        "render", "adr", "-", "--lint", stdin=decision.replace("Full Title", "TODO")
    )
    assert code == ExitCode.LINT and out == ""
    assert err == "args: D0001-todo.md\nD0001-todo.md: TODO found\n"
    assert sorted(project_dir.rglob("*")) == before


@pytest.mark.usefixtures("project_dir")
def test_render_lint_without_linter_exits_1(cli) -> None:
    code, out, err = cli(
        "render", "adr", "-", "--lint", stdin=dump(INPUTS[models.Decision])
    )
    assert code == ExitCode.CONFIG and "No linter set" in err and not out
