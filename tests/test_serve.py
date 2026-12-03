"""`protonotary serve`, the MCP server on fastmcp (0.1.0:S0013, 0.1.0:D0054, 0.1.0:D0056).

The server tests use fastmcp's in-memory client and skip without the `[mcp]` extra; the
command-line refusals run without it.
"""

import asyncio
import importlib.util
import json
import os
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from protonotary.builtin.jkrenzer import models
from protonotary.errors import ExitCode
from protonotary.ops import Effect, Tier, tools
from protonotary.ops.tools import Grant, Mode, Toolbox
from protonotary.project import Project

from .conftest import edit
from .test_models import INPUTS

HAS_FASTMCP = importlib.util.find_spec("fastmcp") is not None
needs_fastmcp = pytest.mark.skipif(not HAS_FASTMCP, reason="needs the [mcp] extra")

DECISION = INPUTS[models.Decision]
SEARCH_TOOLS = {"search_tools", "call_tool"}
CODE_TOOLS = {"search", "get_schema", "execute"}


def _missing(*names: str) -> Callable[..., Any]:
    found = importlib.util.find_spec

    def find_spec(name: str, *args: Any, **kwargs: Any) -> Any:
        return None if name in names else found(name, *args, **kwargs)

    return find_spec


# The command line, with or without fastmcp


def test_serve_without_the_extra(cli, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", _missing("fastmcp"))
    code, out, err = cli("serve")
    assert code == ExitCode.CONFIG and out == ""
    assert "protonotary[mcp]" in err


def test_other_commands_do_not_import_fastmcp(project_dir: Path) -> None:
    del project_dir
    code = (
        "import sys; from protonotary.cli import main; main(['hash']); "
        "print('fastmcp' in sys.modules, 'protonotary.serve' in sys.modules)"
    )
    import subprocess  # pylint: disable=import-outside-toplevel

    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
    )
    assert done.stdout.splitlines()[-1] == "False False"


@needs_fastmcp
@pytest.mark.parametrize(
    "args, message",
    [
        (["--tier", "root"], "--tier: unknown value 'root'"),
        (["--tools", "doctor,bogus"], "--tools: unknown tool bogus"),
        (["--mode", "code", "--allow-exec"], "--mode code cannot be combined"),
        (["--mode", "all"], "--mode: unknown value 'all'"),
    ],
)
def test_serve_usage_errors(
    cli, project_dir: Path, args: list[str], message: str
) -> None:
    del project_dir
    code, out, err = cli("serve", *args)
    assert code == ExitCode.CONFIG and out == "", err
    assert message in err


@needs_fastmcp
def test_code_mode_without_its_extra(
    cli, project_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del project_dir
    monkeypatch.setattr(importlib.util, "find_spec", _missing("pydantic_monty"))
    code, _, err = cli("serve", "--mode", "code")
    assert code == ExitCode.CONFIG and "protonotary[mcp-code]" in err
    monkeypatch.setenv(tools.MODE_ENV, "code")
    assert cli("serve")[0] == ExitCode.CONFIG


# The server, in memory


def _run(
    toolbox: Toolbox,
    mode: Mode,
    body: Callable[[Any], Awaitable[Any]],
    project: Project | None = None,
) -> Any:
    from fastmcp import Client  # pylint: disable=import-outside-toplevel

    from protonotary import serve  # pylint: disable=import-outside-toplevel

    async def main() -> Any:
        async with Client(serve.server(toolbox, mode, project)) as client:
            return await body(client)

    return asyncio.run(main())


async def _names(client: Any) -> set[str]:
    return {t.name for t in await client.list_tools()}


def _monty_works() -> bool:
    if importlib.util.find_spec("pydantic_monty") is None:
        return False
    try:
        from pydantic_monty._binary import (  # pylint: disable=import-outside-toplevel
            find_monty_binary,
        )

        find_monty_binary()
    except (ImportError, FileNotFoundError):
        return False
    return True


@needs_fastmcp
@pytest.mark.parametrize("tier", list(Tier))
def test_served_tools_match_the_tools_column(project_dir: Path, tier: Tier) -> None:
    """The descriptor table test: the tools served per tier are the `tools` column."""
    del project_dir
    assert _run(Toolbox(Grant(tier)), Mode.TOOLS, _names) == tools.table_tools(tier)


@needs_fastmcp
def test_allow_list_narrows_the_served_tools(project_dir: Path) -> None:
    del project_dir
    box = Toolbox(Grant(Tier.PROPOSE, tools=frozenset({"doctor", "build"})))
    assert _run(box, Mode.TOOLS, _names) == {"doctor"}


@needs_fastmcp
@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("tier", [Tier.READ, Tier.PROPOSE])
def test_denied_tools_are_absent_in_every_mode(
    project_dir: Path, tier: Tier, mode: Mode
) -> None:
    del project_dir
    if mode is Mode.CODE and importlib.util.find_spec("pydantic_monty") is None:
        pytest.skip("needs the [mcp-code] extra")
    denied = "build"
    allowed = "list_records"

    async def body(client: Any) -> None:
        names = await _names(client)
        if mode is Mode.TOOLS:
            assert allowed in names and denied not in names
            refused = await client.call_tool(denied, {}, raise_on_error=False)
            assert refused.is_error
        elif mode is Mode.SEARCH:
            assert names == SEARCH_TOOLS
            found = await client.call_tool(
                "search_tools", {"query": "build render lock documents"}
            )
            listed = {t["name"] for t in found.structured_content["result"]}
            assert listed and denied not in listed
            refused = await client.call_tool(
                "call_tool", {"name": denied, "arguments": {}}, raise_on_error=False
            )
            assert refused.is_error and "Unknown tool" in refused.content[0].text
            done = await client.call_tool(
                "call_tool", {"name": allowed, "arguments": {}}
            )
            assert done.structured_content["records"]
        else:
            assert names == CODE_TOOLS
            schema = await client.call_tool(
                "get_schema", {"tools": [denied]}, raise_on_error=False
            )
            assert f"not found: {denied}" in schema.content[0].text
            if not _monty_works():
                return
            refused = await client.call_tool(
                "execute",
                {"code": f"return await call_tool({denied!r}, {{}})"},
                raise_on_error=False,
            )
            assert refused.is_error and "Unknown tool" in refused.content[0].text
            done = await client.call_tool(
                "execute",
                {
                    "code": f"r = await call_tool({allowed!r}, {{}})\nreturn len(r['records'])"
                },
            )
            assert int(done.content[0].text) > 0

    _run(Toolbox(Grant(tier)), mode, body)


@needs_fastmcp
def test_annotations_follow_the_effect_class(project_dir: Path) -> None:
    del project_dir

    async def body(client: Any) -> dict[str, Any]:
        return {t.name: t.annotations for t in await client.list_tools()}

    found = _run(Toolbox(Grant(Tier.ADMIN)), Mode.TOOLS, body)
    for agent_tool in tools.TOOLS:
        hints = found[agent_tool.name]
        effect = agent_tool.row.effect
        assert hints.read_only_hint is (effect is Effect.READ)
        assert hints.idempotent_hint is (True if effect is Effect.READ else None)
        if effect is not Effect.READ:
            assert hints.destructive_hint is (effect is Effect.DESTRUCTIVE)


@needs_fastmcp
@pytest.mark.usefixtures("project_dir")
def test_results_and_errors() -> None:
    project = Project.load(None)

    async def body(client: Any) -> None:
        assert (
            "propose" in client.instructions and "show_proposal" in client.instructions
        )
        listed = {t.name: t for t in await client.list_tools()}
        record = listed["render_decision"].input_schema["properties"]["record"]
        assert "consequences" in record["properties"]
        assert listed["get_record"].output_schema["title"] == "RenderedRecord"

        found = await client.call_tool("get_record", {"id": "D0001"})
        assert found.structured_content["id"] == "D0001"
        assert found.structured_content["uuid"]
        assert found.meta["protonotary"] == {
            "exit": 0,
            "name": "success",
            "messages": [],
        }

        drift = await client.call_tool("check_project", {})
        assert not drift.is_error and drift.structured_content["checked"] is True
        assert drift.meta["protonotary"]["name"] == "drift"

        missing = await client.call_tool(
            "get_record", {"id": "D9999"}, raise_on_error=False
        )
        assert missing.is_error
        assert missing.structured_content == {
            "exit": 1,
            "name": "config",
            "message": "Unknown record ID D9999",
            "details": {},
        }
        invalid = await client.call_tool(
            "render_record",
            {"kind": "adr", "record": {"id": "D0001"}},
            raise_on_error=False,
        )
        assert invalid.is_error and invalid.structured_content["name"] == "input"
        assert invalid.structured_content["exit"] == 2

        staged = await client.call_tool(
            "propose_record", {"kind": "adr", "record": DECISION}
        )
        proposal = staged.structured_content["proposal"]
        assert proposal["source"] == "mcp:propose_record"
        assert staged.meta["protonotary"]["messages"][0]["code"] == "staged"

    _run(Toolbox(Grant(Tier.PROPOSE)), Mode.TOOLS, body, project)


@needs_fastmcp
def test_refusals_are_not_permitted(project_dir: Path) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
            linter={"type": "builtin.shell", "command": [sys.executable, "-c", "1/0"]}
        ),
    )

    async def body(client: Any) -> None:
        linted = await client.call_tool(
            "lint_record_markdown", {"markdown": "# x\n"}, raise_on_error=False
        )
        assert linted.is_error
        assert linted.structured_content["name"] == "not_permitted"
        assert linted.structured_content["exit"] == 1
        assert "--allow-exec" in linted.structured_content["message"]
        rendered = await client.call_tool("render_decision", {"record": DECISION})
        assert rendered.structured_content["lint"]["skipped_reason"] == (
            "execution not allowed"
        )
        edit(
            project_dir / "protonotary.yaml",
            lambda d: d["config"]["protonotary"].update(serve={"max_tier": "read"}),
        )
        lowered = await client.call_tool("propose_build", {}, raise_on_error=False)
        assert lowered.is_error
        assert lowered.structured_content["name"] == "not_permitted"
        assert "tier read" in lowered.structured_content["message"]

    _run(Toolbox(Grant(Tier.PROPOSE)), Mode.TOOLS, body)


@needs_fastmcp
def test_held_lock_is_blocked(project_dir: Path) -> None:
    state = project_dir / ".protonotary"
    state.mkdir()
    holder = {"pid": 4242, "host": "elsewhere", "command": "build"}
    (state / "write.lock").write_text(json.dumps(holder), encoding="utf-8")

    async def body(client: Any) -> None:
        built = await client.call_tool("build", {}, raise_on_error=False)
        assert built.is_error
        assert built.structured_content["name"] == "blocked"
        assert built.structured_content["exit"] == ExitCode.BLOCKED
        assert "pid 4242 on elsewhere" in built.structured_content["message"]

    _run(Toolbox(Grant(Tier.APPLY)), Mode.TOOLS, body)


@needs_fastmcp
def test_serve_over_stdio(project_dir: Path) -> None:
    """One real start: `protonotary serve` over stdio, with stdout as the protocol channel."""
    from fastmcp import Client  # pylint: disable=import-outside-toplevel
    from fastmcp.client.transports import (  # pylint: disable=import-outside-toplevel
        StdioTransport,
    )

    transport = StdioTransport(
        command=sys.executable,
        args=[
            "-c",
            "from protonotary.cli import run; run()",
            "serve",
            "--tier",
            "read",
        ],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        cwd=str(project_dir),
    )

    async def main() -> tuple[set[str], Any]:
        async with Client(transport) as client:
            names = await _names(client)
            return names, await client.call_tool("list_records", {})

    names, listed = asyncio.run(main())
    assert names == tools.table_tools(Tier.READ)
    assert listed.structured_content["records"]
