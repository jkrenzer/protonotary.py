"""The MCP server (0.1.0:S0013): `protonotary serve`, on fastmcp, over stdio only.

fastmcp comes with the `[mcp]` extra (0.1.0:D0011); only the `serve` command imports this
module. The server is a thin adapter over a `protonotary.ops.tools.Toolbox`: the toolbox decides
which tools exist, loads the project for every call and checks the authority again; this module
registers its tools on fastmcp, picks the disclosure mode (0.1.0:D0056) and translates results
and errors into MCP tool results (0.1.0:D0055). stdout is the protocol channel; logs go to
stderr (0.1.0:D0048).
"""

import importlib.util
import traceback
from typing import Any

import anyio.to_thread
from fastmcp import FastMCP
from fastmcp.tools.base import Tool, ToolResult
from mcp_types import ToolAnnotations
from pydantic import PrivateAttr

from . import __version__
from .errors import ConfigError, ExitCode, ProtonotaryError
from .ops.table import Effect
from .ops.tools import INSTRUCTIONS, AgentTool, Mode, Toolbox
from .project import Project
from .results import ErrorInfo, Result

SERVER_NAME = "protonotary-records"

MAX_TOOL_CALLS = 50
"""The most tool calls one `execute` makes in `code` mode (0.1.0:D0056)."""

CODE_EXTRA_HINT = (
    "serve --mode code needs the [mcp-code] extra (fastmcp's code-mode sandbox): "
    "pip install 'protonotary[mcp-code]'"
)


def annotations(agent_tool: AgentTool) -> ToolAnnotations:
    """Tool annotations from the tool's effect class (0.1.0:S0013); advisory only. MCP
    assumes a tool that is not read-only to be destructive, so `stage` and `write` tools say
    they are not."""
    effect = agent_tool.row.effect
    if effect is Effect.READ:
        return ToolAnnotations(read_only_hint=True, idempotent_hint=True)
    return ToolAnnotations(
        read_only_hint=False, destructive_hint=effect is Effect.DESTRUCTIVE
    )


def error_object(exc: BaseException) -> ErrorInfo:
    """The error object of 0.1.0:D0055 for an exception a call raised."""
    if isinstance(exc, ProtonotaryError):
        return ErrorInfo(
            exit=int(exc.code),
            name=exc.name,
            message=str(exc),
            details=dict(exc.details),
        )
    return ErrorInfo(
        exit=int(ExitCode.INTERNAL),
        name="internal",
        message=f"internal error: {type(exc).__name__}: {exc}",
        details={"traceback": "".join(traceback.format_exception(exc))},
    )


def error_result(exc: BaseException) -> ToolResult:
    """An MCP error result (`isError`) whose structured content is the error object."""
    error = error_object(exc).model_dump(mode="json")
    return ToolResult(content=error["message"], structured_content=error, is_error=True)


def tool_result(result: Result) -> ToolResult:
    """A successful call: the result model as structured content. A finding such as drift or
    lint problems is a result, not an error; its exit code and the messages the command line
    prints on stderr travel in `_meta.protonotary`."""
    code = result.exit_code
    return ToolResult(
        structured_content=result.model_dump(mode="json"),
        meta={
            "protonotary": {
                "exit": int(code),
                "name": code.name.lower(),
                "messages": [m.model_dump(mode="json") for m in result.messages],
            }
        },
    )


class OperationTool(Tool):  # pylint: disable=abstract-method
    """A fastmcp tool that calls one agent tool of a toolbox."""

    _toolbox: Toolbox = PrivateAttr()

    @classmethod
    def of(
        cls, toolbox: Toolbox, agent_tool: AgentTool, project: Project | None
    ) -> "OperationTool":
        made = cls(
            name=agent_tool.name,
            description=agent_tool.description,
            parameters=agent_tool.input_schema(project),
            output_schema=agent_tool.row.result.model_json_schema(),
            annotations=annotations(agent_tool),
            tags={agent_tool.row.effect.value},
        )
        made._toolbox = toolbox  # pylint: disable=protected-access
        return made

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        try:
            result = await anyio.to_thread.run_sync(
                self._toolbox.call, self.name, arguments
            )
        except Exception as exc:  # pylint: disable=broad-exception-caught
            return error_result(exc)
        return tool_result(result)


def check_mode(mode: Mode) -> None:
    """Refuse `code` mode without its extra, at start (0.1.0:D0056)."""
    if mode is Mode.CODE and importlib.util.find_spec("pydantic_monty") is None:
        raise ConfigError(CODE_EXTRA_HINT)


def server(
    toolbox: Toolbox, mode: Mode = Mode.TOOLS, project: Project | None = None
) -> FastMCP:
    """The MCP server over `toolbox`'s tools. The tier filter and the allow-list apply
    before the disclosure transform, so a tool outside them is neither listed nor found nor
    callable in any mode (0.1.0:D0056). `project` supplies the kind schemas of the legacy
    render tools."""
    check_mode(mode)
    mcp = FastMCP(SERVER_NAME, instructions=INSTRUCTIONS, version=__version__)
    for agent_tool in toolbox.tools():
        mcp.add_tool(OperationTool.of(toolbox, agent_tool, project))
    if mode is Mode.SEARCH:
        from fastmcp.server.transforms.search import (  # pylint: disable=import-outside-toplevel
            BM25SearchTransform,
        )

        mcp.add_transform(BM25SearchTransform())
    elif mode is Mode.CODE:
        from fastmcp.experimental.transforms.code_mode import (  # pylint: disable=import-outside-toplevel
            CodeMode,
        )

        mcp.add_transform(CodeMode(max_tool_calls=MAX_TOOL_CALLS))
    return mcp


def run(toolbox: Toolbox, mode: Mode, project: Project | None) -> None:
    """Serve over stdio until the client closes the connection."""
    server(toolbox, mode, project).run(transport="stdio", show_banner=False)
