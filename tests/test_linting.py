"""The `builtin.shell` linter, `lint` and `render --lint` (0.1.0:D0008, 0.1.0:R0018)."""

import json
import sys
from pathlib import Path

import pytest

from protonotary.api import LintContext
from protonotary.builtin.jkrenzer import models
from protonotary.errors import ConfigError, ExitCode
from protonotary.linting import ShellLinter
from protonotary.lock import read_lock
from protonotary.yamlio import dump

from .conftest import edit, record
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
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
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
        (
            {"command": ["protonotary-no-such-program"]},
            "cannot run protonotary-no-such",
        ),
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
        "config.protonotary" in err and "linter.timeout: floats are not allowed" in err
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


def test_lint_files_on_disk(cli, project_dir: Path, checker: list[str]) -> None:
    """`lint --files` checks documents where they are; findings on stdout, nothing written."""
    use_linter(project_dir, command=checker)
    assert cli("build")[0] == 0
    folder = project_dir / "arch" / "decisions"
    first, second = sorted(folder.glob("D000[12]-*.md"))
    before = {p: p.read_bytes() for p in project_dir.rglob("*") if p.is_file()}
    code, out, err = cli("lint", "--files", str(first), str(second))
    assert code == 0 and out == ""
    assert err == f"args: {first.name} {second.name}\n"
    second.write_text(second.read_text("utf-8") + "TODO\n", "utf-8")
    before[second] = second.read_bytes()
    code, out, err = cli(
        "lint", "--files", "arch/decisions/" + second.name, "--files", str(first)
    )
    assert code == ExitCode.LINT and not err
    assert out == f"args: {second.name} {first.name}\n{second.name}: TODO found\n"
    after = {p: p.read_bytes() for p in project_dir.rglob("*") if p.is_file()}
    assert after == before  # neither the documents nor the lock changed


def test_lint_files_by_lock_only(cli, project_dir: Path, checker: list[str]) -> None:
    """A document the records no longer produce is still known to the lock."""
    use_linter(project_dir, command=checker)
    assert cli("build")[0] == 0
    orphan = next((project_dir / "arch" / "decisions").glob("D0002-*.md"))
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["decisions"]["records"].remove(record(d, "decisions", "D0002")),
    )
    code, out, err = cli("lint", "--files", str(orphan))
    assert code == 0 and out == "" and err == f"args: {orphan.name}\n"


@pytest.mark.parametrize(
    "args, message",
    [
        (["--files", "protonotary.yaml"], "Not a document of any kind"),
        (["--files", "arch/decisions/D0099-nothing.md"], "Not a document of any kind"),
        (["adr", "-", "--files", "x.md"], "not both"),
        (["--files", "x.md", "adr", "-"], "not both"),
        (["adr"], "KIND INPUT, or --files"),
        ([], "KIND INPUT, or --files"),
    ],
)
def test_lint_files_misuse_exits_1(
    cli, project_dir: Path, checker: list[str], args: list[str], message: str
) -> None:
    use_linter(project_dir, command=checker)
    code, out, err = cli("lint", *args)
    assert code == ExitCode.CONFIG and message in err and not out


def test_lint_files_missing_file_exits_1(
    cli, project_dir: Path, checker: list[str]
) -> None:
    use_linter(project_dir, command=checker)
    assert cli("build")[0] == 0
    document = next((project_dir / "arch" / "decisions").glob("D0001-*.md"))
    document.unlink()
    code, out, err = cli("lint", "--files", str(document))
    assert code == ExitCode.CONFIG and "No such file" in err and not out


@pytest.mark.parametrize("mode", ["paths", "stdin"])
def test_lint_files_from_another_working_directory(
    cli,
    project_dir: Path,
    checker: list[str],
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    """Paths are read against the working directory and handed to the linter absolute, so
    `lint --files` works from a subfolder and with --data from outside the project."""
    use_linter(project_dir, command=checker, input=mode)  # runs in the project root
    assert cli("build")[0] == 0
    folder = project_dir / "arch" / "decisions"
    document = next(folder.glob("D0001-*.md"))
    document.write_text(document.read_text("utf-8") + "TODO\n", "utf-8")
    found = (
        f"args: {document.name}\n{document.name}: TODO found\n"
        if mode == "paths"
        else "args: -\n-: TODO found\n"
    )
    monkeypatch.chdir(folder)
    code, out, err = cli("lint", "--files", document.name)
    assert code == ExitCode.LINT and out == found and not err
    elsewhere = project_dir.parent / f"{project_dir.name}-elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    data = str(project_dir / "protonotary.yaml")
    code, out, err = cli("--data", data, "lint", "--files", str(document))
    assert code == ExitCode.LINT and out == found and not err
    relative_path = Path("..") / project_dir.name / document.relative_to(project_dir)
    code, out, err = cli("--data", data, "lint", "--files", str(relative_path))
    assert code == ExitCode.LINT and out == found and not err


def test_lint_files_ignores_lock_entries_outside_the_root(
    cli, project_dir: Path, checker: list[str]
) -> None:
    """A lock entry that points outside the project root names no document (0.1.0:D0050)."""
    use_linter(project_dir, command=checker)
    assert cli("build")[0] == 0
    outside = project_dir.parent / f"{project_dir.name}-outside.md"
    outside.write_text("fine\n", "utf-8")
    lock_path = project_dir / "protonotary.lock"
    lock = json.loads(lock_path.read_text("utf-8"))
    entry = next(iter(lock["documents"].values()))
    lock["documents"][f"../{outside.name}"] = entry
    lock_path.write_text(json.dumps(lock), "utf-8")
    read = read_lock(lock_path)
    assert (
        read is not None and f"../{outside.name}" in read.documents
    )  # the lock still reads
    code, out, err = cli("lint", "--files", str(outside))
    assert code == ExitCode.CONFIG and "Not a document of any kind" in err and not out


# Reports the words listed in a `banned.txt` beside each file it is given: a linter whose
# configuration applies by location. Prints each file's folder relative to the working folder.
LOCAL_CHECKER = """
import pathlib, sys

bad = []
for name in sys.argv[1:]:
    path = pathlib.Path(name)
    print("in:", path.parent.as_posix(), "hidden:", path.name.startswith("."))
    rules = path.parent / "banned.txt"
    words = rules.read_text("utf-8").split() if rules.exists() else []
    bad += [f"{path.name}: {w} found" for w in words if w in path.read_text("utf-8")]
print("\\n".join(bad), file=sys.stderr)
sys.exit(3 if bad else 0)
"""


@pytest.fixture(name="local_checker")
def local_checker_fixture(project_dir: Path) -> list[str]:
    (project_dir / "local_checker.py").write_text(LOCAL_CHECKER, "utf-8")
    return [sys.executable, "local_checker.py"]


@pytest.mark.parametrize("command", [["lint"], ["render", "--lint"]])
def test_lint_copy_lies_beside_the_document(
    cli, project_dir: Path, local_checker: list[str], command: list[str]
) -> None:
    """The rendered document is linted in a hidden file in its own folder, so a linter
    configuration next to the document applies; the file is gone afterwards (C-1)."""
    use_linter(project_dir, command=local_checker)
    folder = project_dir / "arch" / "decisions"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "banned.txt").write_text("Forbidden\n", "utf-8")
    before = sorted(project_dir.rglob("*"))
    decision = dump(INPUTS[models.Decision])
    args = [command[0], "adr", "-", *command[1:]]
    code, out, err = cli(*args, stdin=decision)
    assert code == 0, err
    assert "in: arch/decisions hidden: True" in out + err
    code, out, err = cli(*args, stdin=decision.replace("Full Title", "Forbidden"))
    assert code == ExitCode.LINT
    assert "D0001-forbidden.md: Forbidden found" in out + err  # named like the document
    assert sorted(project_dir.rglob("*")) == before


def test_lint_copy_folder_is_removed_again(
    cli, project_dir: Path, local_checker: list[str]
) -> None:
    """A folder the copy needs is created for the run and removed again."""
    use_linter(project_dir, command=local_checker)
    assert not (project_dir / "arch").exists()
    code, out, err = cli("lint", "adr", "-", stdin=dump(INPUTS[models.Decision]))
    assert code == 0 and "in: arch/decisions hidden: True" in err, out + err
    assert not (project_dir / "arch").exists()


def test_lint_copy_is_removed_on_failure(cli, project_dir: Path) -> None:
    use_linter(project_dir, command=["protonotary-no-such-program"])
    folder = project_dir / "arch" / "decisions"
    folder.mkdir(parents=True)
    code, _, err = cli(
        "render", "adr", "-", "--lint", stdin=dump(INPUTS[models.Decision])
    )
    assert code == ExitCode.CONFIG and "cannot run" in err
    assert not list(folder.iterdir())


def test_existing_lint_copy_is_left_alone(
    cli, project_dir: Path, checker: list[str]
) -> None:
    """The copy is created exclusively: a file of its name is not overwritten or removed."""
    use_linter(project_dir, command=checker)
    folder = project_dir / "arch" / "decisions"
    folder.mkdir(parents=True)
    stale = folder / ".D0001-full-title.protonotary-lint.md"
    stale.write_text("someone else's\n", "utf-8")
    code, out, err = cli("lint", "adr", "-", stdin=dump(INPUTS[models.Decision]))
    assert code == ExitCode.INTERNAL and not out
    assert str(stale) in err and "exists" in err
    assert stale.read_text("utf-8") == "someone else's\n"
    assert sorted(folder.iterdir()) == [stale]
