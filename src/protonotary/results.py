"""Result models of the operations (0.1.0:D0055).

Every operation of `protonotary.ops` returns one of these models. The command line prints it as
text, the structured mode serialises it as the envelope's `result` (0.1.0:S0014), and the agent
tools return it as structured content (0.1.0:S0013). The models are public and provisional until
0.1.0: fields may still change.

Besides its fields, a result carries two things no serialisation shows: the exit code the call
ends with (a build under `--check` that finds drift is a result, not an error) and the messages a
command line run prints to stderr, in order.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from .errors import ExitCode
from .linting import LintResult

__all__ = [
    "LintResult",
]

MessageLevel = Literal["info", "warning", "degradation", "error"]


class Message(BaseModel):
    """One message for the user; text mode prints `text` on stderr (0.1.0:S0014)."""

    model_config = ConfigDict(frozen=True)

    level: MessageLevel = Field(
        description="`info`, `warning`, `degradation` or `error`."
    )
    code: str = Field(description="A stable name for the kind of message.")
    path: str | None = Field(
        default=None, description="The file it is about, relative to the project root."
    )
    text: str = Field(description="The line text mode prints on stderr.")


class Result(BaseModel):
    """Base of every result model."""

    _exit: ExitCode = PrivateAttr(default=ExitCode.SUCCESS)
    _messages: list[Message] = PrivateAttr(default_factory=list)

    @property
    def exit_code(self) -> ExitCode:
        """The code the call ends with; non-zero for a finding such as drift or lint problems."""
        return self._exit

    @property
    def messages(self) -> list[Message]:
        """Messages for stderr, in the order text mode prints them."""
        return self._messages

    def ending(self, code: ExitCode) -> "Result":
        """Set the exit code; returns the result itself."""
        self._exit = code
        return self

    def say(
        self, level: MessageLevel, code: str, text: str, path: str | None = None
    ) -> None:
        """Add a message."""
        self._messages.append(Message(level=level, code=code, path=path, text=text))


class LintReport(Result):
    """Result of `lint`: the linter's outcome over a rendered record or documents on disk."""

    lint: LintResult


class RenderedRecord(Result):
    """One record's document, rendered in memory; nothing is written (0.1.0:S0013)."""

    kind: str = Field(description="The record's kind.")
    part: Literal["records", "core_document"] = Field(
        description="`records` for a record, `core_document` for a core document."
    )
    id: str | None = Field(description="The record's ID.")
    uuid: str | None = Field(
        default=None,
        description="The record's stable identity; null when the input has none yet.",
    )
    path: str | None = Field(
        description="Where the document belongs, relative to the project root, POSIX; null "
        "when the record names no valid path."
    )
    markdown: str = Field(description="The document.")
    data_hash: str = Field(
        description="The record's data hash, as written into the document."
    )
    exists: bool = Field(description="Whether a file is at `path`.")
    differs: bool = Field(
        description="Whether that file's bytes differ from `markdown`."
    )
    lint: LintResult | None = Field(
        default=None, description="The lint result, when linting was asked for."
    )


class RecordKind(BaseModel):
    """One document part of a registered kind: its records, or its core document."""

    name: str = Field(
        description="The name that selects it as `kind`: the kind's name for its records, "
        "the core document's first alias for its core."
    )
    kind: str = Field(description="The kind's name.")
    part: Literal["records", "core_document"] = Field(
        description="`records` for the kind's records, `core_document` for its core."
    )
    aliases: list[str] = Field(description="Further names that select it.")
    provider: str = Field(description="The provider that registers the kind.")
    render_tool: str = Field(
        description="The agent tool that renders it: the legacy tool of a built-in kind, "
        "else `render_record`."
    )


class RecordKinds(Result):
    """Result of `list_record_kinds`: every registered kind, provider kinds included."""

    kinds: list[RecordKind]


class RecordInfo(BaseModel):
    """One record of the project."""

    kind: str = Field(description="The record's kind.")
    part: Literal["records", "core_document"] = Field(
        description="`records` for a record, `core_document` for a core document."
    )
    id: str = Field(description="The record's ID.")
    uuid: str | None = Field(
        default=None,
        description="The record's stable identity; null when it has none yet.",
    )
    title: str | None = Field(
        default=None, description="The record's title, when its kind has one."
    )
    path: str | None = Field(
        description="Its document, relative to the project root, POSIX; null when the "
        "record names no valid path."
    )


class RecordList(Result):
    """Result of `list_records`: the project's records and core documents, by kind, then
    ID."""

    records: list[RecordInfo]


class SchemaResult(Result):
    """Result of `schema`: one JSON Schema."""

    name: str = Field(description="The kind, alias or schema target asked for.")
    json_schema: dict[str, Any] = Field(description="The JSON Schema.")


class RecordHash(BaseModel):
    """One record's data hash."""

    id: str
    uuid: str | None = Field(
        default=None,
        description="The record's stable identity; null when it has none yet.",
    )
    data_hash: str


class HashReport(Result):
    """Result of `hash`: data hashes of records, as written into their documents."""

    hashes: list[RecordHash]


class DocumentStatus(BaseModel):
    """What a build found for, or did with, one document (0.1.0:D0049)."""

    status: str = Field(
        description="new, changed, modified, unchanged, removed, orphan or untracked."
    )
    path: str = Field(description="Relative to the project root, POSIX.")


class LockStatus(BaseModel):
    """What a build did with the lock file."""

    status: Literal["updated", "stale", "unchanged"] = Field(
        description="`updated` when written, `stale` when `--check` found it would change."
    )
    path: str


class DegradationInfo(BaseModel):
    """A build input protonotary cannot fingerprint reliably."""

    code: str
    subject: str
    message: str


class BuildReport(Result):
    """Result of `build` and `build --check` (0.1.0:S0013)."""

    checked: bool = Field(description="Whether this was `--check`: nothing written.")
    documents: list[DocumentStatus]
    lock: LockStatus
    degradations: list[DegradationInfo]
    transaction: str | None = Field(
        default=None,
        description="The write transaction's ID; null when nothing was written.",
    )

    @property
    def drift(self) -> bool:
        """Whether the build changes, or would change, anything; untracked files never count."""
        return self.lock.status != "unchanged" or any(
            d.status not in ("unchanged", "untracked") for d in self.documents
        )


class ProposalOperation(BaseModel):
    """One operation of a proposal (0.1.0:S0012)."""

    op: Literal["write", "delete"]
    path: str = Field(description="The target, relative to the project root, POSIX.")
    base: str | None = Field(
        description="The target's digest when staged; null when it did not exist."
    )
    after: str | None = Field(
        description="The target's digest once applied; null after a delete."
    )


class ProposalSummary(Result):
    """A pending proposal (0.1.0:S0013)."""

    id: str
    created: str = Field(description="When it was staged, UTC.")
    source: str = Field(
        description="`cli`, `mcp:<tool>` for an MCP tool or `pydantic-ai:<tool>` for a toolset tool."
    )
    command: str = Field(description="The command that staged it.")
    summary: str
    stale: bool = Field(
        description="Whether a base no longer holds: `apply` refuses it (exit 7)."
    )
    operations: list[ProposalOperation]

    @property
    def state(self) -> Literal["ready", "stale"]:
        return "stale" if self.stale else "ready"


class FileDiff(BaseModel):
    """What applying a proposal changes in one file."""

    path: str
    diff: str | None = Field(
        description="Unified diff from the file now to the staged bytes; null for a file "
        "that is not UTF-8 text."
    )


class ProposalDetail(ProposalSummary):
    """Result of `proposals --show`: a proposal with a unified diff per file."""

    diffs: list[FileDiff]


class ProposeReport(Result):
    """Result of `propose`: the proposal staged, or none when nothing would change."""

    proposal: ProposalSummary | None


class ProposalList(Result):
    """Result of `proposals`: the pending proposals, oldest first."""

    proposals: list[ProposalSummary]


class DiscardReport(Result):
    """Result of `proposals --discard`."""

    id: str
    checked: bool = Field(description="Whether this was `--check`: nothing removed.")


class RecoveryStep(BaseModel):
    """What recovery does, or did, with one file."""

    action: str = Field(description="`restored`, `removed` or `kept`.")
    path: str


class TransactionSettlement(BaseModel):
    """What recovery does, or did, with one incomplete transaction."""

    tx: str
    state: str
    steps: list[RecoveryStep]
    failed: str | None = Field(
        default=None,
        description="Why settling it failed; its journal stays incomplete.",
    )


class RecoveryReport(Result):
    """Result of `recover` and `recover --check`."""

    checked: bool = Field(description="Whether this was `--check`: nothing changed.")
    lock: str | None = Field(
        default=None,
        description="The stale write lock removed, described by its holder.",
    )
    lock_path: str = Field(
        description="The write lock's path, relative to the project root."
    )
    transactions: list[TransactionSettlement]

    @property
    def acted(self) -> bool:
        """Whether recovery changed, or would change, anything."""
        return self.lock is not None or bool(self.transactions)


class ProviderInfo(BaseModel):
    """One loaded provider."""

    name: str
    origin: str
    type: Literal["code", "declarative"]
    fingerprint: str
    kinds: list[str]


class ModelOverrideInfo(BaseModel):
    """A model override of one kind."""

    kind: str
    origins: list[str]
    fingerprint: str
    references: list[str]


class DataModelInfo(BaseModel):
    """The project's root data model."""

    origin: str
    fingerprint: str
    reference: str


class ProvidersReport(Result):
    """Result of `providers`, in load order."""

    providers: list[ProviderInfo]
    model_overrides: list[ModelOverrideInfo]
    data_model: DataModelInfo | None = None


class ExplainReport(Result):
    """Result of `explain`. Provisional: the lines as text mode prints them."""

    id: str
    lines: list[str]


class DoctorReport(Result):
    """Result of `doctor`."""

    notes: list[str]
    problems: list[str] = Field(description="Configuration problems: exit 1.")
    input_problems: list[str] = Field(description="Record data problems: exit 2.")


class VersionInfo(Result):
    """Result of `--version` in the structured mode (0.1.0:S0014)."""

    version: str = Field(description="protonotary's version.")


# The structured mode's envelope (0.1.0:S0014)

RESULT_MODELS: tuple[type[Result], ...] = (
    RenderedRecord,
    RecordKinds,
    RecordList,
    LintReport,
    SchemaResult,
    HashReport,
    BuildReport,
    ProposeReport,
    ProposalList,
    ProposalDetail,
    DiscardReport,
    RecoveryReport,
    ProvidersReport,
    ExplainReport,
    DoctorReport,
    VersionInfo,
)
"""Every result model of an operation; `schema output` describes each of them. The agent
tools' own results (`RecordKinds`, `RecordList`) are among them, so one schema covers every
surface (0.1.0:D0055)."""

AnyResult = (
    RenderedRecord
    | RecordKinds
    | RecordList
    | LintReport
    | SchemaResult
    | HashReport
    | BuildReport
    | ProposeReport
    | ProposalList
    | ProposalDetail
    | DiscardReport
    | RecoveryReport
    | ProvidersReport
    | ExplainReport
    | DoctorReport
    | VersionInfo
)
"""The union of `RESULT_MODELS`, as the envelope's `result`."""


class ErrorInfo(BaseModel):
    """Why a call did not succeed (0.1.0:D0055): the same object in the envelope and in an
    agent tool's error result."""

    exit: int = Field(description="The exit code.")
    name: str = Field(
        description="The exit code's name in lower case, or the error's own name, such as "
        "`not_permitted`."
    )
    message: str = Field(
        description="What went wrong; for a finding such as drift, the exit code's meaning."
    )
    details: dict[str, Any] = Field(
        default_factory=dict, description="Structured facts beyond the message."
    )


class TransactionInfo(BaseModel):
    """A write transaction whose journal is not closed (0.1.0:S0012)."""

    tx: str = Field(description="The transaction's ID.")
    state: str = Field(
        description="`open`, `committed` or `rolling_back`: where it was interrupted."
    )
    started: str | None = Field(
        description="When it began, UTC; null when its journal does not say."
    )


class LockHolder(BaseModel):
    """What the write lock says about the process holding it; every field is null when the
    lock cannot be read."""

    pid: int | None = None
    host: str | None = None
    command: str | None = None
    tx: str | None = Field(
        default=None, description="The transaction it runs; null outside one."
    )
    started: str | None = Field(default=None, description="When it took the lock, UTC.")


class ProjectState(BaseModel):
    """The project's write state after the command (0.1.0:S0014)."""

    incomplete_transactions: list[TransactionInfo] = Field(
        description="Interrupted writes that await `protonotary recover`, oldest first."
    )
    write_lock: LockHolder | None = Field(
        description="The write lock's holder; null when no lock is held."
    )
    pending_proposals: int = Field(description="How many proposals are pending.")


class Envelope(BaseModel):
    """The one JSON document `--json-output` prints (0.1.0:S0014)."""

    v: Literal[1] = Field(default=1, description="The envelope's format version.")
    command: str | None = Field(
        description="The command run, `version` for `--version`; null when the command "
        "line or request named none."
    )
    exit: int = Field(description="The exit code, the same as without `--json-output`.")
    name: str = Field(description="The exit code's name in lower case.")
    result: AnyResult | None = Field(
        description="The operation's result; null when the command failed before a result "
        "existed."
    )
    messages: list[Message] = Field(
        description="What text mode prints on stderr besides the error and the linter's "
        "output, in order."
    )
    state: ProjectState | None = Field(
        description="The project's write state after the command; null when the project "
        "did not load."
    )
    error: ErrorInfo | None = Field(description="Null on success.")


def output_schema() -> dict[str, Any]:
    """The JSON Schema of the envelope; its `$defs` hold every result model (0.1.0:S0014)."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        **Envelope.model_json_schema(),
    }
