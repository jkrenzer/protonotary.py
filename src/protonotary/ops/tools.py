"""The agent tools over the operations (0.1.0:S0013), free of any agent framework.

One `AgentTool` per tool of the descriptor table's `tools` column: its name, description,
arguments (a pydantic model, so every front end derives the same input schema) and the
operation it calls. A `Toolbox` is one server's set of tools: it filters them by the granted
authority tier, the execution switch and the `--tools` allow-list (0.1.0:D0054), loads the
project again for every call (0.1.0:S0012) and checks tier and execution again before the
operation runs, so a front end that forgets the filter still cannot exceed the tier. The MCP
server (`protonotary.serve`) and the pydantic-ai toolset are thin adapters over a toolbox: they
only translate its results and errors (0.1.0:D0055). Provisional until 0.1.0.
"""

import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..errors import ConfigError, ExitCode, NotPermitted, ProtonotaryError, violations
from ..paths import RootOptions
from ..project import Project
from ..results import ErrorInfo, Result
from . import core, proposals
from .table import BY_NAME, LEGACY_RENDER_TOOLS, OPERATIONS, Effect, Operation
from .tiers import DEFAULT_TIER, Tier, admitted, check_permitted

TIER_ENV = "PROTONOTARY_SERVE_TIER"
MODE_ENV = "PROTONOTARY_SERVE_MODE"


class Mode(StrEnum):
    """How a server discloses its tools (0.1.0:D0056)."""

    TOOLS = "tools"
    """Every tool of the tier is listed."""
    SEARCH = "search"
    """The client lists `search_tools` and `call_tool`."""
    CODE = "code"
    """Experimental: `search`, `get_schema` and `execute`, sandboxed Python."""


DEFAULT_MODE = Mode.TOOLS

INSTRUCTIONS = """\
Protonotary keeps a project's records (decisions, requirements, specifications and the kinds of
its providers) as data and renders each into a Markdown document. The data is the source of
truth; never write or edit a rendered document or the lock file yourself.

1. Find what exists with `list_record_kinds`, `list_records` and `get_record`; read a kind's
   fields and their descriptions with `get_record_schema`.
2. Draft a record as data and check it with `render_record` (or the kind's own render tool,
   named by `list_record_kinds`): it validates the record and returns the document it renders,
   with the configured linter's findings when this server may run it.
3. Propose instead of writing files: `propose_record` stages one record with the documents,
   core index and lock it changes; `propose_delete_record` stages a removal; `propose_build`
   stages what a build would write. Nothing in the project changes until a proposal is applied.
4. Review a proposal with `show_proposal`, which shows a unified diff per file; `list_proposals`
   names the pending ones and whether they are stale.
5. Keep `addresses` and `addressed_by` reciprocal: when a record addresses another, the other
   names it in `addressed_by`, and the other way round. `doctor` reports one-sided links.
6. A human usually applies proposals. Only a server started with a higher authority tier offers
   `apply_proposal`, `build` and `recover`; tools this server does not offer are not available
   to you.

Every tool returns its result as structured content; a failing call returns an error object
`{exit, name, message, details}`, where `name` says why, such as `input` for invalid record
data, `blocked` for a held write lock or `not_permitted` for a call outside this server's
authority.
"""
"""The server instructions (0.1.0:S0013)."""


class _Args(BaseModel):
    """Arguments of a tool; the front ends derive its input schema from this model."""

    model_config = ConfigDict(extra="forbid")


class NoArgs(_Args):
    pass


class RecordArgs(_Args):
    record: dict[str, Any] = Field(
        description="The record as data, a mapping of its kind's fields."
    )


class KindRecordArgs(_Args):
    kind: str = Field(
        description="A kind or alias, such as `decisions`, `adr` or `adr-core`, or a "
        "provider's kind; `list_record_kinds` names them."
    )
    record: dict[str, Any] = Field(
        description="The record as data, a mapping of the kind's fields; "
        "`get_record_schema` describes them."
    )


class KindArgs(_Args):
    kind: str = Field(
        description="A kind or alias, such as `decisions`, `adr` or `adr-core`, or a "
        "provider's kind."
    )


class LintMarkdownArgs(_Args):
    markdown: str = Field(description="The Markdown text to lint.")
    path: str | None = Field(
        default=None,
        description="Where the text belongs, relative to the project root: it is linted in "
        "a temporary copy beside that path, so the linter's configuration for that place "
        "applies. Without it, the copy goes into protonotary's state tree.",
    )


class ListRecordsArgs(_Args):
    kind: str | None = Field(
        default=None, description="Only the records of this kind or alias."
    )


class IdArgs(_Args):
    id: str = Field(description="A record ID, bare or absolute, or a record's uuid.")


class ProposalIdArgs(_Args):
    id: str = Field(description="The proposal's ID.")


class CheckProjectArgs(_Args):
    strict: bool = Field(
        default=False, description="Also fail on degradations (exit 4)."
    )


class BuildArgs(_Args):
    check: bool = Field(
        default=False, description="Write nothing; report what would change (exit 3)."
    )
    strict: bool = Field(
        default=False, description="Also fail on degradations (exit 4)."
    )


class CheckArgs(_Args):
    check: bool = Field(
        default=False, description="Change nothing; report what would change (exit 3)."
    )


class ApplyArgs(_Args):
    id: str | None = Field(
        default=None, description="The proposal; default: the only pending one."
    )
    check: bool = Field(
        default=False, description="Write nothing; report what would change (exit 3)."
    )


class DiscardArgs(_Args):
    id: str = Field(description="The proposal's ID.")
    check: bool = Field(
        default=False, description="Remove nothing; report whether it would (exit 3)."
    )


@dataclass(frozen=True)
class Call:
    """One tool call: the project loaded for it and the authority it runs with."""

    tool: str
    project: Project | None
    """`None` only for a tool that loads the project itself (`doctor`)."""
    tier: Tier
    allow_exec: bool
    source: str
    """The proposal source for a staging tool, `mcp:<tool>` on the MCP server."""
    loading: "Loading"

    @property
    def loaded(self) -> Project:
        assert self.project is not None
        return self.project


Runner = Callable[[Call, Any], Result]


@dataclass(frozen=True)
class AgentTool:
    """One agent tool (0.1.0:S0013)."""

    name: str
    operation: str
    """The descriptor table row it belongs to."""
    description: str
    args: type[_Args]
    run: Runner
    needs_data: bool = True
    """Whether the call needs the project's data file; the render tools also work without."""
    loads: bool = True
    """Whether the toolbox loads the project for the call; `doctor` loads it itself."""
    kind: str | None = None
    """The kind or alias a legacy render tool fixes: its `record` takes that kind's schema."""

    @property
    def row(self) -> Operation:
        return BY_NAME[self.operation]

    def input_schema(self, project: Project | None = None) -> dict[str, Any]:
        """The tool's input schema. A legacy render tool's `record` is the JSON Schema of its
        kind's model, for `project`'s registry; without a project, a plain object."""
        schema = self.args.model_json_schema()
        schema.pop("title", None)
        if self.kind is not None and project is not None:
            spec, part = project.registry.lookup(self.kind)
            model = spec.model_for(part).model_json_schema()
            schema.setdefault("$defs", {}).update(model.pop("$defs", {}))
            description = schema["properties"]["record"].get("description")
            schema["properties"]["record"] = {**model, "description": description}
        return schema


# The tools


def _render_tool(kind: str) -> Runner:
    def run(call: Call, args: RecordArgs) -> Result:
        return core.render(
            call.loaded,
            kind,
            args.record,
            lint=True,
            lint_if_set=True,
            allow_execution=call.allow_exec,
        )

    return run


def _render_record(call: Call, args: KindRecordArgs) -> Result:
    return _render_tool(args.kind)(call, RecordArgs(record=args.record))


def _record_schema(call: Call, args: KindArgs) -> Result:
    call.loaded.registry.lookup(args.kind)  # a kind or alias, not another schema name
    return core.schema(call.loaded, args.kind)


def _build(call: Call, args: BuildArgs) -> Result:
    return core.build(call.loaded, check=args.check, strict=args.strict)


_LEGACY_DESCRIPTIONS = {
    "adr": "a decision record",
    "arr": "a requirement record",
    "asr": "a specification record",
    "adr-core": "the decisions core document",
    "arr-core": "the requirements core document",
    "asr-core": "the specifications core document",
}

_RENDER_TEXT = (
    "Validate {what} and render its document in memory; nothing is written. Returns the "
    "Markdown, the path it belongs at, whether a file is there and differs, and the "
    "configured linter's result: the linter runs only when this server allows execution, "
    "else `lint.ran` is false."
)

_CORE_TEXT = (
    " Its `records` index is generated from the project's records, as a build does; do not "
    "give it."
)


def _legacy_render_tools() -> list[AgentTool]:
    return [
        AgentTool(
            name=name,
            operation="render",
            description=_RENDER_TEXT.format(what=_LEGACY_DESCRIPTIONS[kind])
            + (_CORE_TEXT if kind.endswith("-core") else ""),
            args=RecordArgs,
            run=_render_tool(kind),
            needs_data=False,
            kind=kind,
        )
        for name, kind in LEGACY_RENDER_TOOLS.items()
    ]


def _tools() -> tuple[AgentTool, ...]:  # pylint: disable=too-many-locals
    return (
        AgentTool(
            name="list_record_kinds",
            operation="list_record_kinds",
            description="List every registered record kind, provider kinds included: the "
            "name to pass as `kind`, its aliases, its provider and the tool that renders it.",
            args=NoArgs,
            run=lambda call, _: core.list_kinds(call.loaded),
            needs_data=False,
        ),
        AgentTool(
            name="get_record_schema",
            operation="schema",
            description="The JSON Schema of a record kind, with every field's description.",
            args=KindArgs,
            run=_record_schema,
            needs_data=False,
        ),
        *_legacy_render_tools(),
        AgentTool(
            name="render_record",
            operation="render",
            description=_RENDER_TEXT.format(what="a record of any registered kind")
            + " A core document's `records` index is generated from the project's records.",
            args=KindRecordArgs,
            run=_render_record,
            needs_data=False,
        ),
        AgentTool(
            name="lint_record_markdown",
            operation="lint",
            description="Lint Markdown text with the configured linter and return its "
            "findings (exit 5 when it reports problems). A linter that runs an external "
            "program needs a server started with --allow-exec; otherwise the call is "
            "refused with `not_permitted`.",
            args=LintMarkdownArgs,
            run=lambda call, args: core.lint_markdown(
                call.loaded, args.markdown, args.path, allow_execution=call.allow_exec
            ),
            needs_data=False,
        ),
        AgentTool(
            name="list_records",
            operation="list_records",
            description="List the project's records: kind, ID, uuid, title and document path.",
            args=ListRecordsArgs,
            run=lambda call, args: core.list_records(call.loaded, args.kind),
        ),
        AgentTool(
            name="get_record",
            operation="get_record",
            description="One record by its ID or uuid, with its document rendered as a "
            "build would write it, the path, and whether the file on disk differs.",
            args=IdArgs,
            run=lambda call, args: core.get_record(call.loaded, args.id),
        ),
        AgentTool(
            name="check_project",
            operation="check_project",
            description="Check that every document and the lock are up to date, as "
            "`build --check`: lists what a build would change; writes nothing.",
            args=CheckProjectArgs,
            run=lambda call, args: core.build(
                call.loaded, check=True, strict=args.strict
            ),
        ),
        AgentTool(
            name="doctor",
            operation="doctor",
            description="Check the project's configuration, data and write state, as "
            "`protonotary doctor`; also when the project does not load.",
            args=NoArgs,
            run=lambda call, _: core.doctor(
                call.loading.data,
                overrides=call.loading.overrides,
                root=call.loading.root,
            ),
            loads=False,
        ),
        AgentTool(
            name="explain",
            operation="explain",
            description="Explain why a record's documents would be rebuilt: the digest "
            "parts that moved since the lock.",
            args=IdArgs,
            run=lambda call, args: core.explain(call.loaded, args.id),
        ),
        AgentTool(
            name="list_proposals",
            operation="list_proposals",
            description="List the pending proposals, oldest first, each with its operations "
            "and whether it is stale.",
            args=NoArgs,
            run=lambda call, _: proposals.list_proposals(call.loaded),
        ),
        AgentTool(
            name="show_proposal",
            operation="show_proposal",
            description="Show a proposal with a unified diff per file, from the file now to "
            "the staged content.",
            args=ProposalIdArgs,
            run=lambda call, args: proposals.show_proposal(call.loaded, args.id),
        ),
        AgentTool(
            name="propose_build",
            operation="propose",
            description="Stage exactly what a build would write as one proposal; nothing in "
            "the project changes. Returns the proposal, or null when nothing would change.",
            args=NoArgs,
            run=lambda call, _: proposals.propose_build(
                call.loaded, source=call.source
            ),
        ),
        AgentTool(
            name="propose_record",
            operation="propose",
            description="Validate one record, write it into the data (replacing the record "
            "of its ID, or the kind's core) and stage the data file with the documents, core "
            "index and lock it changes as one proposal; nothing in the project changes.",
            args=KindRecordArgs,
            run=lambda call, args: proposals.propose_record(
                call.loaded, args.kind, args.record, source=call.source
            ),
        ),
        AgentTool(
            name="propose_delete_record",
            operation="propose",
            description="Stage removing a record from its data file together with its "
            "documents, the core index and the lock, as one proposal.",
            args=IdArgs,
            run=lambda call, args: proposals.propose_delete(
                call.loaded, args.id, source=call.source
            ),
        ),
        AgentTool(
            name="apply_proposal",
            operation="apply",
            description="Apply a proposal while every file it changes still has the content "
            "it was staged against, as one journalled transaction, and remove it. A stale "
            "proposal is refused (`blocked`): propose the change again.",
            args=ApplyArgs,
            run=lambda call, args: proposals.apply(
                call.loaded, args.id, check=args.check
            ),
        ),
        AgentTool(
            name="build",
            operation="build",
            description="Render every document whose inputs changed and update the lock, "
            "through one journalled write transaction.",
            args=BuildArgs,
            run=_build,
        ),
        AgentTool(
            name="recover",
            operation="recover",
            description="Roll back write transactions an interruption left incomplete. It "
            "never breaks a held write lock; that needs a human.",
            args=CheckArgs,
            run=lambda call, args: core.recover(call.loaded, check=args.check),
        ),
        AgentTool(
            name="discard_proposal",
            operation="discard_proposal",
            description="Remove a pending proposal; this cannot be undone.",
            args=DiscardArgs,
            run=lambda call, args: proposals.discard_proposal(
                call.loaded, args.id, check=args.check
            ),
        ),
    )


TOOLS: tuple[AgentTool, ...] = _tools()
"""Every agent tool, in the order a server lists them."""

TOOLS_BY_NAME: dict[str, AgentTool] = {t.name: t for t in TOOLS}

TOOL_NAMES: frozenset[str] = frozenset(TOOLS_BY_NAME)


def tool(name: str) -> AgentTool:
    """The tool `name`; a `KeyError` names an unknown one."""
    return TOOLS_BY_NAME[name]


# Authority


def _rank(tier: Tier) -> int:
    return list(Tier).index(tier)


def lowered(tier: Tier, limit: str | None) -> Tier:
    """`tier`, lowered to `limit` when that is lower."""
    if limit is None:
        return tier
    return min(tier, Tier(limit), key=_rank)


@dataclass(frozen=True)
class Grant:
    """The authority a server instance runs with (0.1.0:D0054)."""

    tier: Tier = DEFAULT_TIER
    allow_exec: bool = False
    tools: frozenset[str] | None = None
    """The `--tools` allow-list; `None` admits every tool of the tier."""

    def offers(self, agent_tool: AgentTool) -> bool:
        """Whether the server registers `agent_tool`."""
        return admitted(agent_tool.row, self.tier) and (
            self.tools is None or agent_tool.name in self.tools
        )


@dataclass(frozen=True)
class Loading:
    """How every call loads the project: the run's `--data`, `--set`, `--root` and
    `--root-discovery`."""

    data: Path | None = None
    overrides: Mapping[str, Any] | None = None
    root: RootOptions | None = None

    def load(self, *, require_data: bool = True) -> Project:
        return Project.load(
            self.data,
            require_data=require_data,
            overrides=self.overrides,
            root=self.root,
        )


@dataclass(frozen=True)
class Settings:
    """What `serve` runs with, from its options, the environment and the project."""

    grant: Grant
    mode: Mode
    notes: list[str] = field(default_factory=list)
    """Lines for stderr: what the project configuration lowered."""


def _choice(enum: type[StrEnum], value: str, source: str) -> Any:
    try:
        return enum(value)
    except ValueError:
        known = ", ".join(e.value for e in enum)  # type: ignore[attr-defined]
        raise ConfigError(
            f"{source}: unknown value {value!r}; one of {known}"
        ) from None


def settings(  # pylint: disable=too-many-arguments
    *,
    tier: str | None = None,
    allow_exec: bool = False,
    tools: Sequence[str] | None = None,
    mode: str | None = None,
    environ: Mapping[str, str] | None = None,
    project: Project | None = None,
) -> Settings:
    """Resolve the tier (`--tier`, else $PROTONOTARY_SERVE_TIER, else `propose`), the mode
    (`--mode`, else $PROTONOTARY_SERVE_MODE, else `config/protonotary/serve/mode`, else
    `tools`) and the allow-list; the project configuration then only lowers the tier and
    turns execution off (0.1.0:D0054, 0.1.0:D0056). Invalid values, unknown tool names and
    `code` together with `--allow-exec` are usage errors (exit 1)."""
    env = environ or {}
    notes: list[str] = []
    if tier is not None:
        granted = _choice(Tier, tier, "--tier")
    elif env.get(TIER_ENV):
        granted = _choice(Tier, env[TIER_ENV], TIER_ENV)
    else:
        granted = DEFAULT_TIER
    limits = project.config.serve if project is not None else None
    if limits is not None:
        effective = lowered(granted, limits.max_tier)
        if effective != granted:
            notes.append(
                f"tier lowered from {granted} to {effective} by "
                "config/protonotary/serve/max_tier"
            )
        granted = effective
        if allow_exec and not limits.allow_exec:
            notes.append(
                "--allow-exec turned off by config/protonotary/serve/allow_exec"
            )
    if mode is not None:
        chosen = _choice(Mode, mode, "--mode")
    elif env.get(MODE_ENV):
        chosen = _choice(Mode, env[MODE_ENV], MODE_ENV)
    elif limits is not None and limits.mode is not None:
        chosen = Mode(limits.mode)
    else:
        chosen = DEFAULT_MODE
    if chosen is Mode.CODE and allow_exec:
        raise ConfigError(
            "--mode code cannot be combined with --allow-exec until the code sandbox has "
            "been reviewed"
        )
    allowed = None
    if tools is not None:
        unknown = sorted(set(tools) - TOOL_NAMES)
        if unknown:
            raise ConfigError(
                f"--tools: unknown tool {', '.join(unknown)}; one of "
                + ", ".join(sorted(TOOL_NAMES))
            )
        allowed = frozenset(tools)
        above = sorted(n for n in allowed if not admitted(tool(n).row, granted))
        if above:
            notes.append(
                f"--tools names {', '.join(above)}, above tier {granted}; not offered"
            )
    exec_on = allow_exec and (limits is None or limits.allow_exec)
    return Settings(Grant(granted, exec_on, allowed), chosen, notes)


def split_names(text: str) -> list[str]:
    """The names of a `--tools NAME,...` value."""
    return [name.strip() for name in text.split(",") if name.strip()]


# The toolbox


class Toolbox:
    """One server's tools and the calls into them; it holds no project between calls."""

    SOURCE: ClassVar[str] = "mcp"

    def __init__(
        self, grant: Grant, loading: Loading | None = None, *, source: str = SOURCE
    ) -> None:
        self.grant = grant
        self.loading = loading or Loading()
        self.source = source

    def tools(self) -> list[AgentTool]:
        """The tools this server offers, in listing order."""
        return [t for t in TOOLS if self.grant.offers(t)]

    def call(self, name: str, arguments: Mapping[str, Any] | None = None) -> Result:
        """Run the tool `name`. Loads the project again, lowers the authority by its
        configuration, checks tier and execution in the operation layer, then runs the
        operation. Raises `ProtonotaryError`s, `NotPermitted` for a tool outside the tier or
        the allow-list."""
        if name not in TOOL_NAMES:
            raise ConfigError(f"Unknown tool {name}")
        agent_tool = tool(name)
        if not self.grant.offers(agent_tool):
            check_permitted(agent_tool.operation, tier=self.grant.tier)
            raise NotPermitted(
                f"{name} is not among the tools this server offers (--tools); start "
                f"`protonotary serve` with it in --tools to allow it"
            )
        try:
            args = agent_tool.args.model_validate(dict(arguments or {}))
        except ValidationError as exc:
            raise ConfigError(
                "\n".join([f"Invalid arguments for {name}:", *violations(exc)])
            ) from exc
        project = (
            self.loading.load(require_data=agent_tool.needs_data)
            if agent_tool.loads
            else None
        )
        tier, allow_exec = self.grant.tier, self.grant.allow_exec
        if project is not None:
            limits = project.config.serve
            tier = lowered(tier, limits.max_tier)
            allow_exec = allow_exec and limits.allow_exec
        check_permitted(agent_tool.operation, tier=tier, allow_exec=allow_exec)
        result = agent_tool.run(
            Call(
                tool=name,
                project=project,
                tier=tier,
                allow_exec=allow_exec,
                source=f"{self.source}:{name}",
                loading=self.loading,
            ),
            args,
        )
        if project is not None and agent_tool.row.effect is Effect.READ:
            result.messages[:0] = core.interrupted(project)
        return result


def table_tools(tier: Tier) -> set[str]:
    """The tools the descriptor table's `tools` column gives `tier` (0.1.0:S0013)."""
    return {name for op in OPERATIONS if admitted(op, tier) for name in op.tools}


# What the front ends translate


def error_object(exc: BaseException) -> ErrorInfo:
    """The error object of 0.1.0:D0055 for an exception a call raised; an unexpected one is
    `internal`, with its traceback in `details`."""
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


def outcome(result: Result) -> dict[str, Any]:
    """A successful call's exit code, its name and the messages the command line prints on
    stderr, `{exit, name, messages}`: a finding such as drift or lint problems is a result,
    not an error (0.1.0:S0013)."""
    code = result.exit_code
    return {
        "exit": int(code),
        "name": code.name.lower(),
        "messages": [m.model_dump(mode="json") for m in result.messages],
    }
