"""The pydantic-ai toolset (0.1.0:S0013): protonotary's agent tools for a pydantic-ai agent.

pydantic-ai comes with the `[pydantic-ai]` extra (0.1.0:D0011) and is imported only inside
`toolset()`, so this module imports without it. The toolset is a thin adapter over a
`protonotary.ops.tools.Toolbox`, like the MCP server (`protonotary.serve`): the toolbox decides
which tools exist, loads the project for every call and checks the authority again; this module
registers its tools on a pydantic-ai `FunctionToolset` and translates results and errors
(0.1.0:D0055). The toolset offers no disclosure modes (0.1.0:D0056). Provisional until 0.1.0.
"""

import dataclasses
import importlib.util
import json
import logging
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .errors import ConfigError, ProtonotaryError
from .ops.table import Effect
from .ops.tiers import DEFAULT_TIER, Tier
from .ops.tools import (
    INSTRUCTIONS,
    AgentTool,
    Loading,
    Mode,
    Toolbox,
    error_object,
    outcome,
    settings,
    split_names,
)
from .paths import RootOptions
from .project import Project

if TYPE_CHECKING:
    from pydantic_ai import FunctionToolset, Tool

logger = logging.getLogger(__name__)

TOOLSET_ID = "protonotary"
"""The toolset's `id`, which pydantic-ai's durable execution needs."""

SOURCE = "pydantic-ai"
"""The proposal source of a staging tool is `pydantic-ai:<tool>`."""

PYDANTIC_AI_EXTRA_HINT = (
    "the pydantic-ai toolset needs the [pydantic-ai] extra: "
    "pip install 'protonotary[pydantic-ai]'"
)


def toolset(
    root: str | os.PathLike[str] | None = None,
    *,
    data: str | os.PathLike[str] | None = None,
    tier: Tier | str = DEFAULT_TIER,
    allow_exec: bool = False,
    tools: Sequence[str] | str | None = None,
) -> "FunctionToolset[Any]":
    """A pydantic-ai `FunctionToolset` with the MCP server's tools: the same names,
    arguments, descriptions and result models, filtered by the same authority `tier`,
    execution switch `allow_exec` and allow-list `tools` (0.1.0:S0013, 0.1.0:D0054).

    `root` and `data` say which project the tools work on, as `--root` and `--data` do;
    without them the project is found from the working directory. The
    project's configuration can only lower the tier and turn execution off, here and again on
    every call. A project that does not load still gets its toolset, with a warning: every
    call fails until it loads, and the `doctor` tool says why.

    A call returns its result model in a `ToolReturn` whose `metadata["protonotary"]` is
    `{exit, name, messages}`. An error of protonotary, `not_permitted` for a call outside the
    authority included, is a `ToolFailed` whose message is the error object
    `{exit, name, message, details}` as JSON; the agent run goes on. The staging, writing and
    destructive tools are sequential: pydantic-ai runs them alone.

    Raises `ConfigError` (exit 1) without the `[pydantic-ai]` extra, for an unknown tier and
    for an unknown tool name."""
    if importlib.util.find_spec("pydantic_ai") is None:
        raise ConfigError(PYDANTIC_AI_EXTRA_HINT)
    from pydantic_ai import (  # pylint: disable=import-outside-toplevel
        FunctionToolset,
    )

    loading = Loading(
        data=Path(data) if data is not None else None,
        root=RootOptions(root=Path(root)) if root is not None else None,
    )
    try:
        project: Project | None = loading.load(require_data=False)
    except ProtonotaryError as exc:
        project = None
        logger.warning(
            "the project does not load; calls fail until it does, and doctor says why: %s",
            exc,
        )
    names = split_names(tools) if isinstance(tools, str) else tools
    found = settings(
        tier=str(tier),
        allow_exec=allow_exec,
        tools=list(names) if names is not None else None,
        mode=Mode.TOOLS.value,
        environ={},
        project=project,
    )
    for note in found.notes:
        logger.warning("%s", note)
    toolbox = Toolbox(found.grant, loading, source=SOURCE)
    return FunctionToolset(
        [_tool(toolbox, agent_tool, project) for agent_tool in toolbox.tools()],
        id=TOOLSET_ID,
        instructions=INSTRUCTIONS,
    )


def _tool(
    toolbox: Toolbox, agent_tool: AgentTool, project: Project | None
) -> "Tool[Any]":
    """A pydantic-ai tool that calls one agent tool of `toolbox`. The input schema is the
    MCP server's; the toolbox validates the arguments, so pydantic-ai does not."""
    from pydantic_ai import Tool  # pylint: disable=import-outside-toplevel

    made: Tool[Any] = Tool.from_schema(
        _caller(toolbox, agent_tool.name),
        name=agent_tool.name,
        description=agent_tool.description,
        json_schema=agent_tool.input_schema(project),
        sequential=agent_tool.row.effect is not Effect.READ,
    )
    made.function_schema = dataclasses.replace(
        made.function_schema,
        return_schema=agent_tool.row.result.model_json_schema(),
    )
    return made


def _caller(toolbox: Toolbox, name: str) -> Callable[..., Any]:
    """The tool function: the toolbox's call, its result in a `ToolReturn`, its errors as
    `ToolFailed`. Any other exception is a defect and ends the run, as pydantic-ai does.
    """
    from pydantic_ai import ToolReturn  # pylint: disable=import-outside-toplevel
    from pydantic_ai.exceptions import (  # pylint: disable=import-outside-toplevel
        ToolFailed,
    )

    def call(**arguments: Any) -> Any:
        try:
            result = toolbox.call(name, arguments)
        except ProtonotaryError as exc:
            error = error_object(exc).model_dump(mode="json")
            raise ToolFailed(json.dumps(error, ensure_ascii=False)) from exc
        return ToolReturn(
            return_value=result, metadata={"protonotary": outcome(result)}
        )

    call.__name__ = name
    return call
