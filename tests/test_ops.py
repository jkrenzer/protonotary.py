"""The operation layer: descriptor table, authority check and result models (0.1.0:D0047,
0.1.0:D0054, 0.1.0:D0055, 0.1.0:S0013)."""

import re
import sys
from pathlib import Path
from typing import Any

import pytest
import typer

from protonotary import ops, results
from protonotary.builtin.jkrenzer import models
from protonotary.cli import app
from protonotary.errors import (
    ExitCode,
    InputError,
    NotPermitted,
    ProtonotaryError,
    WriteBlocked,
)
from protonotary.ops import Effect, Executes, Tier
from protonotary.project import Project

from .conftest import edit
from .test_models import INPUTS

GLOBAL_OPTIONS = {"--help"}


def _commands() -> dict[str, Any]:
    """The click commands of the command line, by name."""
    return dict(typer.main.get_command(app).commands)  # type: ignore[attr-defined]


def _declared(cli: str) -> tuple[set[str], set[str]]:
    """The options and argument metavars a `cli` column names."""
    options: set[str] = set()
    arguments: set[str] = set()
    after_option = False
    for word in re.findall(r"--[\w-]+|[A-Z][A-Z_]*", cli):
        if word.startswith("--"):
            options.add(word)
        elif not after_option:  # an option's own metavar is no argument
            arguments.add(word)
        after_option = word.startswith("--")
    return options, arguments


def _actual(command: Any) -> tuple[set[str], set[str]]:
    """The long options and visible argument metavars of a click command."""
    options: set[str] = set()
    arguments: set[str] = set()
    for param in command.params:
        if param.param_type_name == "option":
            options.update(o for o in param.opts if o.startswith("--"))
        elif not getattr(param, "hidden", False):
            arguments.add((param.metavar or param.name).upper().rstrip("."))
    return options - GLOBAL_OPTIONS, arguments


def test_every_command_has_a_row() -> None:
    rows = {op.command for op in ops.OPERATIONS if op.command}
    assert rows == set(_commands())


@pytest.mark.parametrize(
    "command", sorted({op.command for op in ops.OPERATIONS if op.command})
)
def test_command_line_matches_cli_column(command: str) -> None:
    """A command serving several rows (`proposals`) takes the union of their `cli` columns."""
    options: set[str] = set()
    arguments: set[str] = set()
    for op in ops.OPERATIONS:
        if op.command == command:
            assert op.cli is not None
            declared = _declared(op.cli)
            options |= declared[0]
            arguments |= declared[1]
    assert _actual(_commands()[command]) == (options, arguments)


@pytest.mark.parametrize(
    "op",
    [op for op in ops.OPERATIONS if op.effect in (Effect.WRITE, Effect.DESTRUCTIVE)],
    ids=lambda op: op.name,
)
def test_writing_commands_take_check(op: ops.Operation) -> None:
    """0.1.0:D0040 as a table test."""
    assert op.cli is not None and op.command is not None
    assert "--check" in op.cli and "--check" in _actual(_commands()[op.command])[0]


def test_table_rows_are_consistent() -> None:
    names = [op.name for op in ops.OPERATIONS]
    assert len(names) == len(set(names))
    tools = [tool for op in ops.OPERATIONS for tool in op.tools]
    assert len(tools) == len(set(tools))
    for op in ops.OPERATIONS:
        assert op.name == "serve" or issubclass(op.result, results.Result)
        assert ops.operation(op.name) is op


def test_tiers_admit_effect_classes() -> None:
    allowed = {
        tier: {op.name for op in ops.OPERATIONS if ops.admitted(op, tier)}
        for tier in Tier
    }
    assert "build" not in allowed[Tier.PROPOSE] and "build" in allowed[Tier.APPLY]
    assert "check_project" in allowed[Tier.READ]
    assert allowed[Tier.READ] <= allowed[Tier.PROPOSE] <= allowed[Tier.APPLY]
    assert allowed[Tier.ADMIN] == {op.name for op in ops.OPERATIONS}
    assert ops.DEFAULT_TIER is Tier.PROPOSE


def test_check_permitted_refuses_above_the_tier() -> None:
    ops.check_permitted("build")  # the command line: highest tier, execution allowed
    with pytest.raises(NotPermitted, match=r"serve --tier apply") as caught:
        ops.check_permitted("build", tier=Tier.PROPOSE)
    assert caught.value.code == ExitCode.CONFIG and caught.value.name == "not_permitted"
    ops.check_permitted("doctor", tier=Tier.READ)


def test_check_permitted_gates_execution() -> None:
    lint = ops.operation("lint")
    assert lint.executes is Executes.LINTER
    ops.check_permitted("lint", tier=Tier.READ, allow_exec=False, executing=False)
    with pytest.raises(NotPermitted, match="--allow-exec"):
        ops.check_permitted("lint", tier=Tier.ADMIN, allow_exec=False, executing=True)


def test_error_names() -> None:
    assert WriteBlocked("x").name == "blocked"
    assert InputError("x").name == "input"
    assert ProtonotaryError("x").name == "internal"
    assert not ProtonotaryError("x").details


@pytest.mark.parametrize(
    "model", sorted({op.result for op in ops.OPERATIONS if op.result}, key=str)
)
def test_result_schemas_hide_exit_and_messages(model: type[results.Result]) -> None:
    properties = model.model_json_schema()["properties"]
    assert not {"exit_code", "messages", "_exit", "_messages"} & set(properties)


@pytest.mark.usefixtures("project_dir")
def test_operations_return_results_without_printing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = Project.load(None)
    report = ops.build(project, check=True)
    assert report.exit_code == ExitCode.DRIFT and report.drift and report.checked
    assert report.lock.status == "stale"
    assert {d.status for d in report.documents} == {"new"}
    done = ops.build(Project.load(None))
    assert done.exit_code == ExitCode.SUCCESS and done.lock.status == "updated"
    again = ops.build(Project.load(None), check=True)
    assert again.exit_code == ExitCode.SUCCESS and not again.drift
    hashes = ops.hash_records(Project.load(None))
    assert hashes.hashes and all(h.data_hash.startswith("c1:") for h in hashes.hashes)
    assert capsys.readouterr() == ("", "")


def test_render_reports_path_and_difference(project_dir: Path) -> None:
    ops.build(Project.load(None))
    project = Project.load(None)
    raw = INPUTS[models.Decision]
    rendered = ops.render(project, "adr", raw)
    assert rendered.kind == "decisions" and rendered.part == "records"
    assert rendered.id == raw["id"] and rendered.lint is None
    assert rendered.path is not None and not rendered.path.startswith("/")
    on_disk = project_dir / rendered.path
    assert rendered.exists == on_disk.is_file()
    if rendered.exists:
        assert rendered.differs == (on_disk.read_bytes() != rendered.markdown.encode())


def test_render_skips_an_executing_linter_without_permission(project_dir: Path) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
            linter={"type": "builtin.shell", "command": [sys.executable, "-c", "1/0"]}
        ),
    )
    project = Project.load(None)
    raw = INPUTS[models.Decision]
    rendered = ops.render(project, "adr", raw, lint=True, allow_execution=False)
    assert rendered.exit_code == ExitCode.SUCCESS and rendered.lint is not None
    assert not rendered.lint.ran
    assert rendered.lint.skipped_reason == ops.EXECUTION_NOT_ALLOWED
    with pytest.raises(NotPermitted, match="--allow-exec"):
        ops.lint_record(project, "adr", raw, allow_execution=False)
    linted = ops.render(project, "adr", raw, lint=True)
    assert linted.exit_code == ExitCode.LINT and linted.lint is not None
    assert linted.lint.ran and linted.lint.linter == "builtin.shell"
    assert linted.lint.problems and "ZeroDivisionError" in linted.lint.output
