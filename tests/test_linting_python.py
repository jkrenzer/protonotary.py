"""The `builtin.python` linter and the lint result (0.1.0:D0008, 0.1.0:D0055, 0.1.0:R0018)."""

import logging
import sys
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from protonotary.api import LintContext, Linter, LintResult
from protonotary.builtin.jkrenzer import models
from protonotary.errors import ConfigError, ExitCode
from protonotary.linting import NoneLinter, PythonLinter, ShellLinter
from protonotary.project import Project
from protonotary.yamlio import dump

from .conftest import edit
from .test_models import INPUTS

# A function and a class that report "TODO" in the files they are given. Both print, so a test
# can see that what a callable prints stays off stdout.
CHECKS = """
from protonotary.api import LintResult


def check(paths, context, word="TODO"):
    print("checking", len(paths))
    bad = [p.name for p in paths if word in p.read_text("utf-8")]
    return LintResult(
        problems=bool(bad), output="".join(f"{name}: {word}\\n" for name in bad),
        returncode=int(bool(bad)),
    )


class Checker:
    def __init__(self, word="TODO"):
        self.word = word

    def __call__(self, paths, context):
        return check(paths, context, self.word)


def boolean(paths, context):
    return True


def broken(paths, context):
    raise RuntimeError("the checker broke")


def leaves(paths, context):
    raise SystemExit(3)


NOT_CALLABLE = 42
"""

DECISION = dump(INPUTS[models.Decision])


@pytest.fixture(name="checks")
def checks_fixture(project_dir: Path) -> Path:
    (project_dir / "tools").mkdir()
    path = project_dir / "tools" / "checks.py"
    path.write_text(CHECKS, "utf-8")
    return path


def use_python(project_dir: Path, callable_: str, **params) -> None:
    linter = {"type": "builtin.python", "callable": callable_}
    if params:
        linter["params"] = params
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(linter=linter),
    )


@pytest.mark.usefixtures("checks")
def test_function_with_params(cli, project_dir: Path) -> None:
    use_python(project_dir, "tools/checks.py:check")
    code, out, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.SUCCESS and out == ""
    assert err == "checking 1\n"  # printed by the callable, kept off stdout
    use_python(project_dir, "tools/checks.py:check", word="Full Title")
    code, out, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.LINT
    assert (
        out == "D0001-full-title.md: Full Title\n"
    )  # the document's name, not the copy's


@pytest.mark.usefixtures("checks")
def test_class_is_instantiated_with_params(cli, project_dir: Path) -> None:
    use_python(project_dir, "tools/checks.py:Checker", word="Full Title")
    code, out, _ = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.LINT and out == "D0001-full-title.md: Full Title\n"


def test_module_reference(
    cli, project_dir: Path, tmp_path_factory: pytest.TempPathFactory, monkeypatch
) -> None:
    folder = tmp_path_factory.mktemp("site")
    (folder / "protonotary_test_checks.py").write_text(CHECKS, "utf-8")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.delitem(sys.modules, "protonotary_test_checks", raising=False)
    use_python(project_dir, "protonotary_test_checks:check", word="Full Title")
    code, out, _ = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.LINT and out == "D0001-full-title.md: Full Title\n"


@pytest.mark.usefixtures("checks")
def test_render_lint_keeps_stdout_for_the_document(cli, project_dir: Path) -> None:
    use_python(project_dir, "tools/checks.py:check")
    code, out, err = cli("render", "adr", "-", "--lint", stdin=DECISION)
    assert code == ExitCode.SUCCESS
    assert out == cli("render", "adr", "-", stdin=DECISION)[1]
    assert err == "checking 1\n"


@pytest.mark.usefixtures("checks")
@pytest.mark.parametrize(
    ("callable_", "message"),
    [
        ("tools/missing.py:check", "builtin.python tools/missing.py:check: "),
        ("tools/checks.py:absent", "tools/checks.py has no absent"),
        ("no_such_module_l3:check", "cannot import no_such_module_l3"),
        ("../outside.py:check", "outside the project root"),
        (
            "tools/checks.py:boolean",
            "builtin.python: tools/checks.py:boolean returned bool, not a "
            "protonotary.api.LintResult",
        ),
        (
            "tools/checks.py:NOT_CALLABLE",
            "tools/checks.py:NOT_CALLABLE is not a function or class",
        ),
    ],
)
def test_load_and_return_errors_exit_1(
    cli, project_dir: Path, callable_: str, message: str
) -> None:
    use_python(project_dir, callable_)
    code, out, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.CONFIG and out == ""
    assert message in err and callable_ in err


@pytest.mark.usefixtures("checks")
def test_exception_exits_1_with_traceback_logged(
    cli, project_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    use_python(project_dir, "tools/checks.py:broken")
    with caplog.at_level(logging.DEBUG, logger="protonotary.linting"):
        code, out, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.CONFIG and out == ""
    assert (
        "error: builtin.python: tools/checks.py:broken failed: "
        "RuntimeError: the checker broke" in err
    )
    assert "Traceback" not in err  # without -v
    logged = [r for r in caplog.records if r.name == "protonotary.linting"]
    assert logged and logged[0].exc_info is not None  # what -v shows


@pytest.mark.usefixtures("checks")
def test_system_exit_is_a_configuration_error(cli, project_dir: Path) -> None:
    use_python(project_dir, "tools/checks.py:leaves")
    code, _, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.CONFIG and "failed: SystemExit: 3" in err


@pytest.mark.usefixtures("checks")
def test_constructor_failure_names_the_class(cli, project_dir: Path) -> None:
    use_python(project_dir, "tools/checks.py:Checker", colour="red")
    code, _, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.CONFIG
    assert "tools/checks.py:Checker could not be created: TypeError" in err


def test_reference_form_is_checked_on_load(cli, project_dir: Path) -> None:
    """A malformed reference fails every command, like other bad linter arguments."""
    use_python(project_dir, "tools/checks.py")
    code, _, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.CONFIG
    assert "config.protonotary.linter.callable" in err and "module:name" in err


def test_nothing_is_imported_on_load_or_without_execution(project_dir: Path) -> None:
    (project_dir / "loud.py").write_text("raise RuntimeError('imported')\n", "utf-8")
    use_python(project_dir, "loud.py:check")
    linter = Project.load().linter()  # loading builds the linter without importing
    assert isinstance(linter, PythonLinter)
    with pytest.raises(ConfigError, match="not allowed"):
        linter.lint([], LintContext(project_dir, allow_execution=False))
    with pytest.raises(ConfigError, match="loud.py failed to load"):
        linter.lint([], LintContext(project_dir))


@pytest.mark.usefixtures("checks")
def test_linter_is_out_of_the_config_digest(project_dir: Path) -> None:
    digest = Project.load().config_digest
    use_python(project_dir, "tools/checks.py:check", word="other")
    project = Project.load()
    assert project.config_digest == digest
    assert not any("checks" in key for key in project.code_fingerprints)


@pytest.mark.usefixtures("checks")
def test_result_names_the_linter(project_dir: Path) -> None:
    (project_dir / "doc.md").write_text("TODO\n", "utf-8")
    context = LintContext(root=project_dir)
    result = PythonLinter(callable="tools/checks.py:check").lint(
        [project_dir / "doc.md"], context
    )
    assert result == LintResult(True, "doc.md: TODO\n", 1, linter="builtin.python")


def test_executes_flags() -> None:
    assert PythonLinter.executes and ShellLinter.executes
    assert not NoneLinter.executes and not Linter.executes


def test_lint_result_shape() -> None:
    """The D0055 fields; a skipped run has a reason and no problems."""
    skipped = LintResult.skipped("execution not allowed", linter="builtin.shell")
    assert TypeAdapter(LintResult).dump_python(skipped) == {
        "problems": False,
        "output": "",
        "returncode": 0,
        "ran": False,
        "linter": "builtin.shell",
        "skipped_reason": "execution not allowed",
    }
    with pytest.raises(ValidationError, match="skipped_reason"):
        LintResult(True, ran=False, skipped_reason="no linter set")
    with pytest.raises(ValidationError, match="skipped_reason"):
        LintResult(False, ran=False)


def test_import_prints_to_stderr_and_cannot_exit(cli, project_dir: Path) -> None:
    (project_dir / "chatty.py").write_text("print('importing')\n" + CHECKS, "utf-8")
    use_python(project_dir, "chatty.py:check")
    code, out, err = cli("lint", "adr", "-", stdin=DECISION)
    assert code == ExitCode.SUCCESS and out == ""
    assert err == "importing\nchecking 1\n"
    (project_dir / "quits.py").write_text("raise SystemExit(4)\n", "utf-8")
    use_python(project_dir, "quits.py:check")
    code, _, err = cli("lint", "adr", "-", stdin=DECISION)
    assert (
        code == ExitCode.CONFIG and "quits.py:check failed to load: SystemExit" in err
    )
