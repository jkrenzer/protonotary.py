"""The agent tools over the operations, without any agent framework (0.1.0:S0013,
0.1.0:D0054, 0.1.0:D0056)."""

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from protonotary import ops
from protonotary.builtin.jkrenzer import models
from protonotary.config import config_digest
from protonotary.errors import (
    ConfigError,
    ExitCode,
    InputError,
    NotPermitted,
    WriteBlocked,
)
from protonotary.ops import Tier, tools
from protonotary.ops.tools import Grant, Mode, Toolbox
from protonotary.project import Project
from protonotary.results import RecordKinds, RecordList, RenderedRecord

from .conftest import edit
from .test_models import INPUTS

DECISION = INPUTS[models.Decision]
FAILING_LINTER = {"type": "builtin.shell", "command": [sys.executable, "-c", "1/0"]}


def _serve_config(project_dir: Path, **values: Any) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(serve=values),
    )


def _linter(project_dir: Path, linter: dict[str, Any]) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(linter=linter),
    )


# The tool table


def test_every_tool_backs_its_row() -> None:
    column = {name for op in ops.OPERATIONS for name in op.tools}
    assert column == tools.TOOL_NAMES
    for agent_tool in tools.TOOLS:
        assert agent_tool.name in agent_tool.row.tools


@pytest.mark.parametrize("tier", list(Tier))
def test_toolbox_offers_the_tools_column_per_tier(tier: Tier) -> None:
    offered = {t.name for t in Toolbox(Grant(tier)).tools()}
    assert offered == tools.table_tools(tier)
    assert ("discard_proposal" in offered) == (tier is Tier.ADMIN)
    assert ("build" in offered) == (tier in (Tier.APPLY, Tier.ADMIN))
    assert ("propose_record" in offered) == (tier is not Tier.READ)


def test_allow_list_narrows_within_the_tier() -> None:
    box = Toolbox(Grant(Tier.READ, tools=frozenset({"doctor", "build"})))
    assert [t.name for t in box.tools()] == ["doctor"]


@pytest.mark.usefixtures("project_dir")
def test_legacy_render_tool_takes_its_kind_schema() -> None:
    project = Project.load(None)
    schema = tools.tool("render_decision").input_schema(project)
    record = schema["properties"]["record"]
    assert record["title"] == "Decision" and "consequences" in record["properties"]
    assert record["description"]
    generic = tools.tool("render_record").input_schema(project)
    assert generic["properties"]["record"]["type"] == "object"
    assert set(generic["required"]) == {"kind", "record"}
    assert tools.tool("render_decision").input_schema()["properties"]["record"][
        "type"
    ] == ("object")


# Settings: option, environment, project configuration


def test_tier_from_option_else_environment_else_propose() -> None:
    assert tools.settings().grant.tier is Tier.PROPOSE
    env = {tools.TIER_ENV: "read"}
    assert tools.settings(environ=env).grant.tier is Tier.READ
    assert tools.settings(tier="apply", environ=env).grant.tier is Tier.APPLY
    with pytest.raises(ConfigError, match=f"{tools.TIER_ENV}: unknown value 'root'"):
        tools.settings(environ={tools.TIER_ENV: "root"})
    with pytest.raises(ConfigError, match="--tier"):
        tools.settings(tier="everything")


def test_configuration_only_lowers(project_dir: Path) -> None:
    _serve_config(project_dir, max_tier="read", allow_exec=False)
    project = Project.load(None)
    found = tools.settings(tier="admin", allow_exec=True, project=project)
    assert found.grant == Grant(Tier.READ, False)
    assert any("lowered from admin to read" in n for n in found.notes)
    assert any("--allow-exec turned off" in n for n in found.notes)
    _serve_config(project_dir, max_tier="admin", allow_exec=True)
    raised = tools.settings(tier="read", project=Project.load(None))
    assert raised.grant == Grant(Tier.READ, False) and not raised.notes


def test_mode_from_option_environment_configuration(project_dir: Path) -> None:
    assert tools.settings().mode is Mode.TOOLS
    _serve_config(project_dir, mode="search")
    project = Project.load(None)
    assert tools.settings(project=project).mode is Mode.SEARCH
    env = {tools.MODE_ENV: "code"}
    assert tools.settings(project=project, environ=env).mode is Mode.CODE
    assert tools.settings(mode="tools", environ=env).mode is Mode.TOOLS
    with pytest.raises(ConfigError, match="--mode: unknown value"):
        tools.settings(mode="all")


@pytest.mark.parametrize(
    "where", [{"mode": "code"}, {"environ": {tools.MODE_ENV: "code"}}]
)
def test_code_mode_refuses_execution(where: dict[str, Any]) -> None:
    with pytest.raises(ConfigError, match="--mode code cannot be combined"):
        tools.settings(allow_exec=True, **where)


def test_tools_allow_list() -> None:
    with pytest.raises(ConfigError, match="--tools: unknown tool bogus"):
        tools.settings(tools=["doctor", "bogus"])
    found = tools.settings(tier="read", tools=tools.split_names("doctor, build,"))
    assert found.grant.tools == frozenset({"doctor", "build"})
    assert found.notes == ["--tools names build, above tier read; not offered"]


def test_serve_settings_stay_out_of_the_digest(project_dir: Path) -> None:
    before = Project.load(None)
    _serve_config(project_dir, max_tier="read", allow_exec=False, mode="search")
    after = Project.load(None)
    assert after.config.serve.max_tier == "read"
    assert config_digest(after.config) == config_digest(before.config)
    with pytest.raises(ConfigError, match="serve"):
        _serve_config(project_dir, max_tier="root")
        Project.load(None)


# Calls


@pytest.mark.usefixtures("project_dir")
def test_call_outside_the_tier_is_refused() -> None:
    box = Toolbox(Grant(Tier.PROPOSE))
    with pytest.raises(NotPermitted, match=r"serve --tier apply") as caught:
        box.call("build")
    assert caught.value.code == ExitCode.CONFIG and caught.value.name == "not_permitted"
    narrowed = Toolbox(Grant(Tier.ADMIN, tools=frozenset({"doctor"})))
    with pytest.raises(NotPermitted, match="--tools"):
        narrowed.call("list_records")
    with pytest.raises(ConfigError, match="Unknown tool nothing"):
        box.call("nothing")


def test_configuration_lowers_every_call(project_dir: Path) -> None:
    """The project loads again for each call, so a lowered limit applies to the next call
    even though the tool is registered (the core check, 0.1.0:D0054)."""
    box = Toolbox(Grant(Tier.APPLY))
    assert box.call("propose_build").exit_code == ExitCode.SUCCESS
    _serve_config(project_dir, max_tier="read")
    with pytest.raises(NotPermitted, match="tier read"):
        box.call("propose_build")
    assert isinstance(box.call("list_records"), RecordList)


def test_data_changes_apply_to_the_next_call(project_dir: Path) -> None:
    box = Toolbox(Grant(Tier.READ))
    before = box.call("list_records", {"kind": "adr"})
    assert isinstance(before, RecordList)
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["decisions"]["records"].append({**DECISION, "id": "D0099"}),
    )
    after = box.call("list_records", {"kind": "adr"})
    assert isinstance(after, RecordList)
    assert len(after.records) == len(before.records) + 1


@pytest.mark.usefixtures("project_dir")
def test_invalid_arguments_are_usage_errors() -> None:
    box = Toolbox(Grant(Tier.READ))
    with pytest.raises(ConfigError, match="Invalid arguments for get_record"):
        box.call("get_record", {})
    with pytest.raises(ConfigError, match="verbose: Extra inputs"):
        box.call("doctor", {"verbose": True})


@pytest.mark.usefixtures("project_dir")
def test_read_tools() -> None:
    box = Toolbox(Grant(Tier.READ))
    kinds = box.call("list_record_kinds")
    assert isinstance(kinds, RecordKinds)
    by_name = {k.name: k for k in kinds.kinds}
    assert by_name["decisions"].render_tool == "render_decision"
    assert by_name["decisions"].aliases == ["adr"]
    assert by_name["adr-core"].part == "core_document"
    assert by_name["adr-core"].render_tool == "render_decision_core"
    listed = box.call("list_records", {"kind": "decisions"})
    assert isinstance(listed, RecordList)
    first = next(r for r in listed.records if r.part == "records")
    by_uuid = box.call("get_record", {"id": first.uuid})
    assert isinstance(by_uuid, RenderedRecord)
    assert (by_uuid.id, by_uuid.path, by_uuid.exists) == (first.id, first.path, False)
    core = box.call("get_record", {"id": "D0000"})
    assert isinstance(core, RenderedRecord) and core.part == "core_document"
    with pytest.raises(ConfigError, match="Unknown record ID D9999"):
        box.call("get_record", {"id": "D9999"})
    schema = box.call("get_record_schema", {"kind": "adr"})
    assert schema.json_schema["title"] == "Decision"  # type: ignore[attr-defined]
    with pytest.raises(ConfigError, match="Unknown kind config"):
        box.call("get_record_schema", {"kind": "config"})
    assert box.call("check_project").exit_code == ExitCode.DRIFT
    assert box.call("doctor").exit_code == ExitCode.SUCCESS


def test_render_tools_lint_only_when_allowed(project_dir: Path) -> None:
    box = Toolbox(Grant(Tier.READ))
    rendered = box.call("render_decision", {"record": DECISION})
    assert isinstance(rendered, RenderedRecord) and rendered.lint is not None
    assert rendered.lint.skipped_reason == ops.NO_LINTER_SET
    with pytest.raises(InputError):
        box.call("render_record", {"kind": "adr", "record": {"id": "D0001"}})
    _linter(project_dir, FAILING_LINTER)
    skipped = box.call("render_record", {"kind": "adr", "record": DECISION})
    assert isinstance(skipped, RenderedRecord) and skipped.lint is not None
    assert skipped.exit_code == ExitCode.SUCCESS
    assert skipped.lint.skipped_reason == ops.EXECUTION_NOT_ALLOWED
    allowed = Toolbox(Grant(Tier.READ, allow_exec=True))
    linted = allowed.call("render_decision", {"record": DECISION})
    assert isinstance(linted, RenderedRecord) and linted.lint is not None
    assert linted.lint.ran and linted.exit_code == ExitCode.LINT


def test_lint_record_markdown(project_dir: Path) -> None:
    box = Toolbox(Grant(Tier.READ))
    with pytest.raises(ConfigError, match="No linter set"):
        box.call("lint_record_markdown", {"markdown": "# Title\n"})
    _linter(project_dir, FAILING_LINTER)
    with pytest.raises(NotPermitted, match="--allow-exec"):
        box.call("lint_record_markdown", {"markdown": "# Title\n"})
    marker = project_dir / "seen.txt"
    script = (
        "import pathlib, sys; p = pathlib.Path(sys.argv[1]); "
        f"pathlib.Path({str(marker)!r}).write_text(str(p.parent)); "
        "print(p.name, p.read_text()); sys.exit(1)"
    )
    _linter(
        project_dir,
        {"type": "builtin.shell", "command": [sys.executable, "-c", script]},
    )
    allowed = Toolbox(Grant(Tier.READ, allow_exec=True))
    found = allowed.call("lint_record_markdown", {"markdown": "# Title\n"})
    assert found.exit_code == ExitCode.LINT
    assert found.lint.output.startswith(
        "document.md # Title"
    )  # type: ignore[attr-defined]
    assert Path(marker.read_text()) == Path(".protonotary", "lint")
    placed = allowed.call(
        "lint_record_markdown", {"markdown": "x\n", "path": "arch/decisions/D0001.md"}
    )
    assert placed.lint.output.startswith("D0001.md x")  # type: ignore[attr-defined]
    assert Path(marker.read_text()) == Path("arch", "decisions")
    assert not (project_dir / "arch").exists()  # the lint copy's folders are removed
    with pytest.raises(ConfigError, match="outside the project root"):
        allowed.call("lint_record_markdown", {"markdown": "x", "path": "../x.md"})
    with pytest.raises(ConfigError, match="state tree"):
        allowed.call(
            "lint_record_markdown", {"markdown": "x", "path": ".protonotary/x.md"}
        )


@pytest.mark.usefixtures("project_dir")
def test_proposals_name_the_tool() -> None:
    box = Toolbox(Grant(Tier.ADMIN))
    staged = box.call("propose_record", {"kind": "adr", "record": DECISION})
    proposal = staged.proposal  # type: ignore[attr-defined]
    assert proposal is not None and proposal.source == "mcp:propose_record"
    shown = box.call("show_proposal", {"id": proposal.id})
    assert shown.diffs  # type: ignore[attr-defined]
    assert [p.id for p in box.call("list_proposals").proposals] == [  # type: ignore[attr-defined]
        proposal.id
    ]
    assert box.call("apply_proposal", {"check": True}).exit_code == ExitCode.DRIFT
    assert box.call("apply_proposal").exit_code == ExitCode.SUCCESS
    deleting = box.call("propose_delete_record", {"id": "D0002"})
    # type: ignore[attr-defined]
    assert deleting.proposal.source == "mcp:propose_delete_record"
    # type: ignore[attr-defined]
    removed = box.call("discard_proposal", {"id": deleting.proposal.id})
    assert removed.exit_code == ExitCode.SUCCESS
    assert box.call("recover").exit_code == ExitCode.SUCCESS


def test_interrupted_and_blocked_writes(project_dir: Path) -> None:
    """Read tools warn while an interrupted write awaits `recover`; writing tools are
    blocked by it and by a held write lock (0.1.0:S0012)."""
    box = Toolbox(Grant(Tier.APPLY))
    tx = project_dir / ".protonotary" / "tx" / "20260101T000000Z-000000"
    tx.mkdir(parents=True)
    (tx / "journal.ndjson").write_text(
        '{"event": "begin", "ts": "2026-01-01T00:00:00Z", "ops": []}\n'
    )
    listed = box.call("list_records")
    assert [m.code for m in listed.messages] == ["interrupted_write"]
    with pytest.raises(WriteBlocked, match="recover"):
        box.call("build")
    shutil.rmtree(tx)
    (project_dir / ".protonotary" / "write.lock").write_text(
        json.dumps({"pid": 4242, "host": "elsewhere", "command": "build"}), "utf-8"
    )
    with pytest.raises(WriteBlocked, match="pid 4242 on elsewhere") as caught:
        box.call("build")
    assert caught.value.name == "blocked"
