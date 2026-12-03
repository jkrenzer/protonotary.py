"""The descriptor table: one row per operation (0.1.0:D0047, 0.1.0:S0013).

Each row declares what an operation can do to the project (its effect class), whether it may run
an external process, how stable it is, the command line that serves it, the agent tools it backs
and its result model. The command line is written by hand; tests check it against this table, and
every `write` or `destructive` command must take `--check` (0.1.0:D0040).
"""

from dataclasses import dataclass
from enum import StrEnum

from ..results import (
    BuildReport,
    DiscardReport,
    DoctorReport,
    ExplainReport,
    HashReport,
    LintReport,
    ProposalDetail,
    ProposalList,
    ProposeReport,
    ProvidersReport,
    RecordKinds,
    RecordList,
    RecoveryReport,
    RenderedRecord,
    Result,
    SchemaResult,
)


class Effect(StrEnum):
    """The most an operation can do to the project; not what one call does."""

    READ = "read"
    """Writes nothing."""
    STAGE = "stage"
    """Writes into the state tree only."""
    WRITE = "write"
    """Changes project files, each change backed up."""
    DESTRUCTIVE = "destructive"
    """Removes what protonotary cannot restore."""


class Executes(StrEnum):
    """Whether an operation may run an external process."""

    NEVER = "never"
    LINTER = "linter"
    """When the configured linter is `builtin.shell` or `builtin.python`."""


class Stability(StrEnum):
    STABLE = "stable"
    PROVISIONAL = "provisional"
    """May change before 0.1.0."""


@dataclass(frozen=True)
class Operation:
    """One row of the descriptor table."""

    name: str
    effect: Effect
    executes: Executes
    stability: Stability
    cli: str | None
    """The command line: the command, its arguments by metavar and its options; none when the
    operation has no command."""
    tools: tuple[str, ...]
    """The agent tools it backs (0.1.0:S0013)."""
    result: type[Result] | None
    """Its result model; `None` for `serve`, which speaks MCP and has no result of its own."""

    @property
    def command(self) -> str | None:
        """The command's name, the first word of `cli`."""
        return self.cli.split()[0] if self.cli else None


OPERATIONS: tuple[Operation, ...] = (
    Operation(
        name="render",
        effect=Effect.READ,
        executes=Executes.LINTER,
        stability=Stability.STABLE,
        cli="render KIND INPUT [--lint]",
        tools=(
            "render_decision",
            "render_requirement",
            "render_specification",
            "render_decision_core",
            "render_requirement_core",
            "render_specification_core",
            "render_record",
        ),
        result=RenderedRecord,
    ),
    Operation(
        name="lint",
        effect=Effect.READ,
        executes=Executes.LINTER,
        stability=Stability.STABLE,
        cli="lint KIND INPUT | lint --files PATH...",
        tools=("lint_record_markdown",),
        result=LintReport,
    ),
    Operation(
        name="list_record_kinds",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli=None,
        tools=("list_record_kinds",),
        result=RecordKinds,
    ),
    Operation(
        name="list_records",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli=None,
        tools=("list_records",),
        result=RecordList,
    ),
    Operation(
        name="get_record",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli=None,
        tools=("get_record",),
        result=RenderedRecord,
    ),
    Operation(
        name="schema",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="schema NAME",
        tools=("get_record_schema",),
        result=SchemaResult,
    ),
    Operation(
        name="hash",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="hash [IDS...]",
        tools=(),
        result=HashReport,
    ),
    Operation(
        name="build",
        effect=Effect.WRITE,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="build [--check] [--strict] [--quiet]",
        tools=("build",),
        result=BuildReport,
    ),
    Operation(
        name="check_project",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli=None,  # `build --check`
        tools=("check_project",),
        result=BuildReport,
    ),
    Operation(
        # `--break-lock` is never offered to an agent (0.1.0:D0054); the `recover` tool
        # cannot break a lock.
        name="recover",
        effect=Effect.WRITE,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="recover [--check] [--break-lock]",
        tools=("recover",),
        result=RecoveryReport,
    ),
    Operation(
        name="propose",
        effect=Effect.STAGE,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="propose [KIND INPUT] [--delete ID]",
        tools=("propose_build", "propose_record", "propose_delete_record"),
        result=ProposeReport,
    ),
    Operation(
        name="list_proposals",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="proposals",
        tools=("list_proposals",),
        result=ProposalList,
    ),
    Operation(
        name="show_proposal",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="proposals --show ID",
        tools=("show_proposal",),
        result=ProposalDetail,
    ),
    Operation(
        name="discard_proposal",
        effect=Effect.DESTRUCTIVE,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="proposals --discard ID [--check]",
        tools=("discard_proposal",),
        result=DiscardReport,
    ),
    Operation(
        name="apply",
        effect=Effect.WRITE,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="apply [ID] [--check]",
        tools=("apply_proposal",),
        result=BuildReport,
    ),
    Operation(
        name="providers",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="providers",
        tools=(),
        result=ProvidersReport,
    ),
    Operation(
        name="explain",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="explain ID",
        tools=("explain",),
        result=ExplainReport,
    ),
    Operation(
        name="doctor",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.STABLE,
        cli="doctor",
        tools=("doctor",),
        result=DoctorReport,
    ),
    Operation(
        # The server itself only loads the project; every tool it offers is a row of its
        # own, gated by the server's tier (0.1.0:D0054). TODO(jörn): effect class of serve.
        name="serve",
        effect=Effect.READ,
        executes=Executes.NEVER,
        stability=Stability.PROVISIONAL,
        cli="serve [--tier read|propose|apply|admin] [--allow-exec] [--tools NAME,...] "
        "[--mode tools|search|code]",
        tools=(),
        result=None,
    ),
)
"""Every operation. A command that serves several rows (`proposals`) has the union of their
`cli` columns as its command line."""

BY_NAME: dict[str, Operation] = {op.name: op for op in OPERATIONS}


def operation(name: str) -> Operation:
    """The row of the operation `name`; a `KeyError` names an unknown one."""
    return BY_NAME[name]


LEGACY_PROVIDER = "builtin.jkrenzer"
"""The provider of the kinds the legacy render tools render."""

LEGACY_RENDER_TOOLS: dict[str, str] = {
    "render_decision": "adr",
    "render_requirement": "arr",
    "render_specification": "asr",
    "render_decision_core": "adr-core",
    "render_requirement_core": "arr-core",
    "render_specification_core": "asr-core",
}
"""The render tools kept from the predecessor, each `render_record` with the kind fixed to
the alias given here (0.1.0:S0013, 0.1.0:R0002)."""
