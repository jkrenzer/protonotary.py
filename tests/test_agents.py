"""The pydantic-ai toolset (0.1.0:S0013, 0.1.0:D0054, 0.1.0:D0055).

The toolset tests run an agent on pydantic-ai's `FunctionModel`, which calls the tools a test
names, and skip without the `[pydantic-ai]` extra; the contract test against the MCP server
also needs the `[mcp]` extra. The refusal without the extra runs without it.
"""

import asyncio
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from protonotary import agents
from protonotary.builtin.jkrenzer import models
from protonotary.errors import ConfigError
from protonotary.ops import Effect, Tier, tools
from protonotary.ops.table import BY_NAME
from protonotary.project import Project

from .conftest import edit
from .test_models import INPUTS

HAS_PYDANTIC_AI = importlib.util.find_spec("pydantic_ai") is not None
HAS_FASTMCP = importlib.util.find_spec("fastmcp") is not None
needs_pydantic_ai = pytest.mark.skipif(
    not HAS_PYDANTIC_AI, reason="needs the [pydantic-ai] extra"
)

DECISION = INPUTS[models.Decision]


@pytest.fixture(autouse=True)
def _no_banner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYDANTIC_AI_NO_BANNER", "1")


def _run(toolset: Any, *calls: tuple[str, dict[str, Any]]) -> list[Any]:
    """Run an agent that makes `calls` in one step and then ends; the tool return parts, in
    call order."""
    from pydantic_ai import Agent  # pylint: disable=import-outside-toplevel
    from pydantic_ai.messages import (  # pylint: disable=import-outside-toplevel
        ModelResponse,
        TextPart,
        ToolCallPart,
        ToolReturnPart,
    )
    from pydantic_ai.models.function import (  # pylint: disable=import-outside-toplevel
        FunctionModel,
    )

    def model(messages: list[Any], info: Any) -> Any:
        del info
        if len(messages) == 1:
            return ModelResponse(
                parts=[
                    ToolCallPart(name, args, tool_call_id=f"call-{n}")
                    for n, (name, args) in enumerate(calls)
                ]
            )
        return ModelResponse(parts=[TextPart("done")])

    done = Agent(FunctionModel(model), toolsets=[toolset]).run_sync("go")
    assert done.output == "done"  # a failed call does not end the run
    returned = {
        part.tool_call_id: part
        for message in done.all_messages()
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    }
    return [returned[f"call-{n}"] for n in range(len(calls))]


def _inlined(schema: Any, defs: dict[str, Any] | None = None) -> Any:
    """`schema` with its local `$ref`s replaced by their definitions, as fastmcp lists it."""
    if defs is None and isinstance(schema, dict):
        defs = schema.get("$defs", {})
    if isinstance(schema, dict):
        if "$ref" in schema:
            name = schema["$ref"].removeprefix("#/$defs/")
            found = {**defs[name], **{k: v for k, v in schema.items() if k != "$ref"}}
            return _inlined(found, defs)
        return {k: _inlined(v, defs) for k, v in schema.items() if k != "$defs"}
    if isinstance(schema, list):
        return [_inlined(v, defs) for v in schema]
    return schema


def _failure(part: Any) -> dict[str, Any]:
    """The error object a failed call returned to the model."""
    assert part.outcome == "failed", part
    return json.loads(part.content)


# Without the extra


def test_toolset_without_the_extra(
    project_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del project_dir
    found = importlib.util.find_spec

    def find_spec(name: str, *args: Any, **kwargs: Any) -> Any:
        return None if name == "pydantic_ai" else found(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    with pytest.raises(ConfigError, match=r"protonotary\[pydantic-ai\]"):
        agents.toolset()


def test_importing_the_module_does_not_import_pydantic_ai() -> None:
    code = (
        "import sys; import protonotary.agents; import protonotary.cli; "
        "print('pydantic_ai' in sys.modules)"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
    )
    assert done.stdout.splitlines()[-1] == "False"


# The tools offered


@needs_pydantic_ai
@pytest.mark.parametrize("tier", list(Tier))
def test_tools_match_the_tools_column(project_dir: Path, tier: Tier) -> None:
    """The descriptor table test: the tools offered per tier are the `tools` column."""
    del project_dir
    toolset = agents.toolset(tier=tier)
    assert set(toolset.tools) == tools.table_tools(tier)
    for name, made in toolset.tools.items():
        row = tools.tool(name).row
        assert made.sequential is (row.effect is not Effect.READ)
        assert made.tool_def.return_schema == row.result.model_json_schema()


@needs_pydantic_ai
def test_default_tier_allow_list_and_usage_errors(project_dir: Path) -> None:
    del project_dir
    assert set(agents.toolset().tools) == tools.table_tools(Tier.PROPOSE)
    narrowed = agents.toolset(tools="doctor,build")
    assert set(narrowed.tools) == {"doctor"}
    assert set(agents.toolset(tier="apply", tools=["build"]).tools) == {"build"}
    with pytest.raises(ConfigError, match="unknown tool bogus"):
        agents.toolset(tools=["doctor", "bogus"])
    with pytest.raises(ConfigError, match="unknown value 'root'"):
        agents.toolset(tier="root")


@needs_pydantic_ai
def test_project_configuration_lowers_the_tier(
    project_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(serve={"max_tier": "read"}),
    )
    toolset = agents.toolset(tier="admin")
    assert set(toolset.tools) == tools.table_tools(Tier.READ)
    assert "tier lowered from admin to read" in caplog.text


@needs_pydantic_ai
def test_root_names_the_project(project_dir: Path, tmp_path_factory: Any) -> None:
    os.chdir(tmp_path_factory.mktemp("elsewhere"))
    (found,) = _run(agents.toolset(project_dir), ("get_record", {"id": "D0001"}))
    assert found.outcome == "success" and found.content.id == "D0001"


@needs_pydantic_ai
@pytest.mark.skipif(not HAS_FASTMCP, reason="needs the [mcp] extra")
@pytest.mark.parametrize("tier", list(Tier))
def test_same_tools_as_the_mcp_server(project_dir: Path, tier: Tier) -> None:
    """The contract test: names, descriptions and input schemas match the MCP server's."""
    del project_dir
    from fastmcp import Client  # pylint: disable=import-outside-toplevel

    from protonotary import serve  # pylint: disable=import-outside-toplevel

    project = Project.load(None)

    async def listed() -> dict[str, Any]:
        mcp = serve.server(tools.Toolbox(tools.Grant(tier)), tools.Mode.TOOLS, project)
        async with Client(mcp) as client:
            return {t.name: t for t in await client.list_tools()}

    served = asyncio.run(listed())
    toolset = agents.toolset(tier=tier)
    assert set(toolset.tools) == set(served)
    for name, made in toolset.tools.items():
        definition = made.tool_def
        assert definition.description == served[name].description
        assert _inlined(definition.parameters_json_schema) == _inlined(
            served[name].input_schema
        )
        assert _inlined(definition.return_schema) == _inlined(
            served[name].output_schema
        )


# Calls


@needs_pydantic_ai
@pytest.mark.usefixtures("project_dir")
def test_a_call_per_effect_class() -> None:
    toolset = agents.toolset(tier="admin")
    found, drift, staged = _run(
        toolset,
        ("get_record", {"id": "D0001"}),
        ("check_project", {}),
        ("propose_record", {"kind": "adr", "record": DECISION}),
    )
    assert BY_NAME["get_record"].effect is Effect.READ
    assert found.outcome == "success"
    assert found.content.id == "D0001" and found.content.uuid
    assert found.metadata == {
        "protonotary": {"exit": 0, "name": "success", "messages": []}
    }
    assert drift.outcome == "success" and drift.content.checked is True
    assert drift.metadata["protonotary"]["name"] == "drift"

    proposal = staged.content.proposal
    assert proposal.source == "pydantic-ai:propose_record"
    assert staged.metadata["protonotary"]["messages"][0]["code"] == "staged"

    (applied,) = _run(toolset, ("apply_proposal", {"id": proposal.id}))
    assert applied.outcome == "success" and applied.content.transaction
    (built,) = _run(toolset, ("build", {}))
    assert built.outcome == "success"
    (staged,) = _run(toolset, ("propose_build", {}))
    assert staged.content.proposal is None  # nothing left to build
    (staged,) = _run(toolset, ("propose_delete_record", {"id": "D0002"}))
    pending = staged.content.proposal.id
    (discarded,) = _run(toolset, ("discard_proposal", {"id": pending}))
    assert BY_NAME["discard_proposal"].effect is Effect.DESTRUCTIVE
    assert discarded.outcome == "success" and discarded.content.id == pending
    (listed,) = _run(toolset, ("list_proposals", {}))
    assert listed.content.proposals == []


@needs_pydantic_ai
@pytest.mark.usefixtures("project_dir")
def test_errors_are_tool_failures() -> None:
    missing, invalid, arguments = _run(
        agents.toolset(),
        ("get_record", {"id": "D9999"}),
        ("render_record", {"kind": "adr", "record": {"id": "D0001"}}),
        ("get_record", {"id": "D0001", "bogus": True}),
    )
    assert _failure(missing) == {
        "exit": 1,
        "name": "config",
        "message": "Unknown record ID D9999",
        "details": {},
    }
    assert _failure(invalid)["name"] == "input" and _failure(invalid)["exit"] == 2
    assert _failure(arguments)["message"].startswith("Invalid arguments for get_record")


@needs_pydantic_ai
def test_refusals_are_not_permitted(project_dir: Path) -> None:
    """The operation layer checks tier and execution on every call."""
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
            linter={"type": "builtin.shell", "command": [sys.executable, "-c", "1/0"]}
        ),
    )
    toolset = agents.toolset()
    linted, rendered = _run(
        toolset,
        ("lint_record_markdown", {"markdown": "# x\n"}),
        ("render_decision", {"record": DECISION}),
    )
    refused = _failure(linted)
    assert refused["name"] == "not_permitted" and refused["exit"] == 1
    assert "--allow-exec" in refused["message"]
    assert rendered.content.lint.skipped_reason == "execution not allowed"

    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(serve={"max_tier": "read"}),
    )
    (lowered,) = _run(toolset, ("propose_build", {}))
    assert _failure(lowered)["name"] == "not_permitted"
    assert "tier read" in _failure(lowered)["message"]


@needs_pydantic_ai
def test_a_project_that_does_not_load(
    project_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project_dir / "protonotary.yaml").write_text("config: [\n", encoding="utf-8")
    toolset = agents.toolset()
    assert "the project does not load" in caplog.text
    assert set(toolset.tools) == tools.table_tools(Tier.PROPOSE)
    listed, doctor = _run(toolset, ("list_records", {}), ("doctor", {}))
    assert _failure(listed)["exit"] == 1
    assert doctor.outcome == "success"


@needs_pydantic_ai
@pytest.mark.usefixtures("project_dir")
def test_a_defect_ends_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    from protonotary.ops import core  # pylint: disable=import-outside-toplevel

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("defect")

    monkeypatch.setattr(core, "list_records", broken)
    with pytest.raises(RuntimeError, match="defect"):
        _run(agents.toolset(), ("list_records", {}))
