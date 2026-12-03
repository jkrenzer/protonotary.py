"""The operations of the command line (0.1.0:D0055).

Each operation is a function over the loaded project that returns a result model of
`protonotary.results`. It never prints and never exits: expected failures raise
`ProtonotaryError` subclasses carrying an exit code, findings (drift, lint problems) set the
result's exit code, and what text mode prints on stderr travels as the result's messages.
Reading a command's input (a file, stdin) is the front end's job; the operations take data.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..api import LintContext, LintResult, ProviderManifest
from ..build import BuildResult
from ..build import explain as explain_record
from ..build import run as run_build
from ..config import config_model
from ..doctor import diagnose
from ..errors import ConfigError, ExitCode, InputError, ProtonotaryError
from ..hashing import data_hash
from ..linting import NoneLinter
from ..lock import Lock, read_lock
from ..paths import RootOptions, confine, inside, relative, template_suffix
from ..project import Project, config_class
from ..registry import Part
from ..rendering import render_document
from ..results import (
    BuildReport,
    DataModelInfo,
    DegradationInfo,
    DoctorReport,
    DocumentStatus,
    ExplainReport,
    HashReport,
    LintReport,
    LockStatus,
    Message,
    ModelOverrideInfo,
    ProviderInfo,
    ProvidersReport,
    RecordHash,
    RecordInfo,
    RecordKind,
    RecordKinds,
    RecordList,
    RecoveryReport,
    RecoveryStep,
    RenderedRecord,
    SchemaResult,
    TransactionSettlement,
    output_schema,
)
from ..write import Pipeline, lint_copy
from ..write.journal import STATE_TEXT
from ..write.recover import Recovery
from ..write.recover import recover as recover_writes
from .proposals import pending_messages
from .table import LEGACY_PROVIDER, LEGACY_RENDER_TOOLS
from .tiers import check_permitted

EXECUTION_NOT_ALLOWED = "execution not allowed"
NO_LINTER_SET = "no linter set"
LINT_TEXT_NAME = "document.md"
"""The name Markdown text linted without a path has, in the state tree."""


def interrupted(project: Project) -> list[Message]:
    """Warnings for a reading command while an interrupted write awaits `recover`
    (0.1.0:S0012); writing commands refuse instead. Empty when the state cannot be read:
    `doctor` and the writing commands report the cause."""
    try:
        incomplete = Pipeline(project.root, project.state_dir).incomplete()
    except (OSError, ProtonotaryError):
        return []
    return [
        Message(
            level="warning",
            code="interrupted_write",
            text=f"warning: transaction {item.tx} is {STATE_TEXT[item.state]}; documents "
            "may mix old and new content. Run `protonotary recover`",
        )
        for item in incomplete
    ]


# render and lint


@dataclass(frozen=True)
class _Rendered:
    """One record's document, rendered in memory."""

    kind: str
    part: str
    record: Any
    text: str


def _render(project: Project, kind: str, raw: Any) -> _Rendered:
    """Validate `raw`, a record of `kind` (a kind or alias), and render its document; a core
    document gets its index from the project's records."""
    spec, part = project.registry.lookup(kind)
    model = spec.model_for(part)
    loaded = model.model_load(raw)
    try:
        record = model.model_validate(loaded)
    except ValidationError as exc:
        raise InputError.from_validation(exc, model) from exc
    if part == "core_document":
        section = project.sections.get(spec.name)
        record = record.index_records(  # type: ignore[attr-defined]
            section.records if section else [],
            suffix=template_suffix(spec.templates.records),
        )
    return _render_validated(project, spec.name, part, record)


def _render_validated(
    project: Project, kind: str, part: Part, record: Any
) -> _Rendered:
    """Render the document of a validated record of `kind`."""
    spec = project.registry.kinds[kind]
    text = render_document(
        record,
        spec.template(part),
        registry=project.registry,
        formatter=project.formatter(),
        context=project.format_context(),
        data_hash=data_hash(record),
        refs=project.ref_context(record),
        extras=project.template_extras(record),
    )
    return _Rendered(spec.name, part, record, text)


def _refused(project: Project, allow_execution: bool) -> bool:
    """Whether the execution switch refuses the configured linter (0.1.0:D0054). With the
    switch on, as on the command line, the linter is not even built here, so its errors keep
    their place after the input's."""
    return not allow_execution and project.linter().executes


def _lint_result(project: Project, result: LintResult, output: str) -> LintResult:
    """The linter's outcome with `output` and, where the linter leaves it unset, the
    configured type as `linter` (0.1.0:D0055)."""
    return replace(
        result, output=output, linter=result.linter or project.config.linter.type
    )


def _lint_rendered(
    project: Project, rendered: _Rendered, allow_execution: bool
) -> LintResult:
    """Run the configured linter on a rendered document in a hidden temporary file beside the
    document's own path, so location-based linter configuration applies (0.1.0:R0018); the
    findings name the document, not the temporary file."""
    linter = project.linter()
    root = project.root
    document = project.document_path(rendered.kind, rendered.record, rendered.part)
    content = rendered.text.encode("utf-8")
    with lint_copy(root, document, content, avoid=project.state_dir) as path:
        result = linter.lint(
            [path], LintContext(root=root, allow_execution=allow_execution)
        )
    return _lint_result(
        project, result, result.output.replace(path.name, document.name)
    )


def render(  # pylint: disable=too-many-arguments
    project: Project,
    kind: str,
    raw: Any,
    *,
    lint: bool = False,
    allow_execution: bool = True,
    lint_if_set: bool = False,
) -> RenderedRecord:
    """Validate one record of `kind` (a kind or alias) and render its document; nothing is
    written. With `lint`, the configured linter checks the document and problems end the call
    with exit 5; without `allow_execution`, a linter that executes is skipped instead
    (0.1.0:S0013). With `lint_if_set` too, as the agent render tools call it, a project
    without a linter skips linting with "no linter set" instead of failing."""
    check_permitted("render", allow_exec=allow_execution)
    rendered = _render(project, kind, raw)
    linted = None
    if lint and _refused(project, allow_execution):
        linted = LintResult.skipped(EXECUTION_NOT_ALLOWED, project.config.linter.type)
    elif lint and lint_if_set and isinstance(project.linter(), NoneLinter):
        linted = LintResult.skipped(NO_LINTER_SET, project.config.linter.type)
    elif lint:
        linted = _lint_rendered(project, rendered, allow_execution)
    return _rendered_result(project, rendered, linted)


def _rendered_result(
    project: Project, rendered: _Rendered, linted: LintResult | None
) -> RenderedRecord:
    """The result of rendering a record: its document, where it belongs and whether the file
    there differs."""
    try:
        document: Path | None = project.document_path(
            rendered.kind, rendered.record, rendered.part
        )
    except ConfigError:
        document = None  # a record whose ID names no valid file name still renders
    on_disk = (
        document.read_bytes() if document is not None and document.is_file() else None
    )
    result = RenderedRecord(
        kind=rendered.kind,
        part=rendered.part,  # type: ignore[arg-type]
        id=getattr(rendered.record, "id", None),
        uuid=getattr(rendered.record, "uuid", None),
        path=relative(project.root, document) if document is not None else None,
        markdown=rendered.text,
        data_hash=data_hash(rendered.record),
        exists=on_disk is not None,
        differs=on_disk != rendered.text.encode("utf-8"),
        lint=linted,
    )
    if linted is not None and linted.problems:
        result.ending(ExitCode.LINT)
    return result


def _lint_report(lint: LintResult) -> LintReport:
    result = LintReport(lint=lint)
    if lint.problems:
        result.ending(ExitCode.LINT)
    return result


def lint_record(
    project: Project, kind: str, raw: Any, *, allow_execution: bool = True
) -> LintReport:
    """Lint one record's document, rendered as by `render`; problems end with exit 5."""
    check_permitted(
        "lint", allow_exec=allow_execution, executing=_refused(project, allow_execution)
    )
    rendered = _render(project, kind, raw)
    return _lint_report(_lint_rendered(project, rendered, allow_execution))


def _document_kinds(project: Project) -> dict[Path, str]:
    """The kind of every document path the project knows, by its records, else by its lock."""
    found: dict[Path, str] = {}
    lock = read_lock(confine(project.root, project.config.lock, setting="lock"))
    if lock is not None:
        for rel, entry in lock.documents.items():
            path = inside(project.root, Path(rel))
            if path is not None:  # a damaged lock names nothing outside
                found[path] = entry.kind
    for kind, section in project.sections.items():
        for part, record in section.documents():
            found[project.document_path(kind, record, part).resolve()] = kind
    return found


def lint_files(
    project: Project, paths: Sequence[Path], *, allow_execution: bool = True
) -> LintReport:
    """Run the configured linter on documents on disk (0.1.0:S0011); each path must be a
    document of a kind and a file. Nothing is written, nothing enters the lock; problems end
    with exit 5."""
    check_permitted(
        "lint", allow_exec=allow_execution, executing=_refused(project, allow_execution)
    )
    kinds = _document_kinds(project)
    unknown = [str(p) for p in paths if p.resolve() not in kinds]
    if unknown:
        raise ConfigError(
            f"Not a document of any kind (by the records or the lock): {', '.join(unknown)}"
        )
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise ConfigError(f"No such file: {', '.join(missing)}")
    # Absolute, per the Linter contract: the paths came relative to the working directory,
    # the linter runs in the project root.
    unique = dict.fromkeys(p.resolve() for p in paths)
    result = project.linter().lint(
        list(unique), LintContext(root=project.root, allow_execution=allow_execution)
    )
    return _lint_report(_lint_result(project, result, result.output))


def lint_markdown(
    project: Project,
    markdown: str,
    path: str | None = None,
    *,
    allow_execution: bool = True,
) -> LintReport:
    """Run the configured linter on Markdown text (the `lint_record_markdown` tool,
    0.1.0:S0013). The text is linted in a hidden temporary file beside `path`, relative to
    the project root, so location-based linter configuration applies (0.1.0:D0008); without
    `path`, in the state tree. The findings name `path`, or `document.md`. Problems end with
    exit 5; a linter that executes is refused without `allow_execution`."""
    check_permitted(
        "lint", allow_exec=allow_execution, executing=_refused(project, allow_execution)
    )
    linter = project.linter()
    root = project.root
    avoid: Path | None = project.state_dir
    if path is None:
        document, avoid = project.state_dir / "lint" / LINT_TEXT_NAME, None
    else:
        document = confine(root, path, setting="path", avoid=avoid)
    with lint_copy(root, document, markdown.encode("utf-8"), avoid=avoid) as copy:
        result = linter.lint(
            [copy], LintContext(root=root, allow_execution=allow_execution)
        )
    return _lint_report(
        _lint_result(project, result, result.output.replace(copy.name, document.name))
    )


# schema and hash


class SchemaTarget(StrEnum):
    """Schemas besides the record kinds."""

    CONFIG = "config"
    DATA = "data"
    PROVIDER = "provider"
    LOCK = "lock"
    OUTPUT = "output"
    """The structured mode's envelope and every result (0.1.0:S0014)."""


def schema(project: Project, name: str) -> SchemaResult:
    """The JSON Schema of a kind or alias, or of a `SchemaTarget`, for the resolved provider
    set, field descriptions included."""
    check_permitted("schema")
    if name == SchemaTarget.CONFIG:
        root = project.root_model.model if project.root_model else None
        base = config_class(root, project.keys)
        found = config_model(project.registry, base=base).model_json_schema()
    elif name == SchemaTarget.DATA:
        model = (
            project.root_model.model
            if project.root_model
            else project.registry.root_model()
        )
        found = model.model_json_schema()
    elif name == SchemaTarget.PROVIDER:
        found = ProviderManifest.model_json_schema(by_alias=True)
    elif name == SchemaTarget.LOCK:
        found = Lock.model_json_schema(by_alias=True)
    elif name == SchemaTarget.OUTPUT:
        found = output_schema()
    else:
        spec, part = project.registry.lookup(name)
        found = spec.model_for(part).model_json_schema()
    return SchemaResult(name=name, json_schema=found)


def hash_records(project: Project, ids: Sequence[str] = ()) -> HashReport:
    """The data hash of the records `ids` (bare or absolute), default all, as written into
    their documents."""
    check_permitted("hash")
    wanted = [project.resolve_id(i) for i in ids] if ids else sorted(project.records)
    unknown = [i for i in wanted if i not in project.records]
    if unknown:
        raise ConfigError(f"Unknown record IDs: {', '.join(unknown)}")
    return HashReport(
        hashes=[
            RecordHash(
                id=i,
                uuid=project.records[i][1].uuid,
                data_hash=data_hash(project.records[i][1]),
            )
            for i in wanted
        ]
    )


# build and recover


def build(
    project: Project, *, check: bool = False, strict: bool = False
) -> BuildReport:
    """Render every document whose inputs changed since the lock and update the lock, through
    one journalled write transaction; with `check`, write nothing. Items without `uuid` get
    one, written into the data in the same transaction; under `check` or `strict` they end
    with exit 2 instead (0.1.0:D0060). Drift under `check` ends with exit 3, degradations
    under `strict` with exit 4."""
    check_permitted("check_project" if check else "build")
    return build_report(
        project,
        run_build(project, check=check, strict=strict),
        check=check,
        strict=strict,
    )


def build_report(
    project: Project, built: BuildResult, *, check: bool = False, strict: bool = False
) -> BuildReport:
    """The result of `build` from what `protonotary.build.run` found and did."""
    lock_status = "unchanged"
    if built.lock_changed:
        lock_status = "stale" if check else "updated"
    result = BuildReport(
        checked=check,
        documents=[DocumentStatus(status=s, path=rel) for rel, s in built.statuses],
        lock=LockStatus(
            status=lock_status, path=str(project.config.lock)
        ),  # type: ignore[arg-type]
        degradations=[
            DegradationInfo(code=d.code, subject=d.subject, message=d.message)
            for d in built.degradations
        ],
        transaction=built.transaction,
    )
    if built.uuids:
        result.say("info", "uuids_filled", built.uuids_text())
    for rel in built.reformatted:
        result.say(
            "warning",
            "data_reformatted",
            f"warning: {rel} does not survive the YAML round trip unchanged; the build "
            "rewrites more of it than the uuids. Check its diff",
            rel,
        )
    for rel, status in built.statuses:
        if status == "untracked" and rel not in built.kept_for_missing_data:
            result.say(
                "warning",
                "untracked",
                f"warning: {rel} is named like a document but no record produces it; "
                "kept (protonotary only deletes files it wrote)",
                path=rel,
            )
    for d in result.degradations:
        result.say(
            "degradation", d.code, f"degradation: {d.code}: {d.subject}: {d.message}"
        )
    # Proposals never expire, so a build names them and those it makes stale (A2-Q12).
    result.messages.extend(pending_messages(project, built.changes, check=check))
    if check and built.drift:
        result.ending(ExitCode.DRIFT)
    elif strict and built.degradations:
        result.ending(ExitCode.DEGRADED)
    return result


def recover(
    project: Project, *, check: bool = False, break_lock: bool = False
) -> RecoveryReport:
    """Settle write transactions that an interruption left incomplete, by rolling them back;
    with `check`, change nothing. A file kept or a failed roll-back ends with exit 1, recovery
    to do under `check` with exit 3. `break_lock` is the user's word that the lock's process
    is gone; agent front ends never pass it (0.1.0:D0054)."""
    check_permitted("recover")
    pipeline = Pipeline(project.root, project.state_dir)
    done = recover_writes(pipeline, check=check, break_lock=break_lock)
    return _recovery_report(done, relative(project.root, pipeline.lock_path))


def _recovery_report(done: Recovery, lock_path: str) -> RecoveryReport:
    acting = not done.checked
    result = RecoveryReport(
        checked=done.checked,
        lock=done.lock,
        lock_path=lock_path,
        transactions=[
            TransactionSettlement(
                tx=item.tx,
                state=item.state,
                steps=[RecoveryStep(action=s.action, path=s.path) for s in item.steps],
                failed=item.failed or item.damaged,
            )
            for item in done.settlements
        ],
    )
    if done.lock is not None:
        verb = "removed" if acting else "would remove"
        result.say(
            "info", "stale_lock", f"{verb} the stale lock: {done.lock}", lock_path
        )
    for item in done.settlements:
        failed = item.failed or item.damaged
        if failed is not None:
            result.say(
                "error",
                "settle_failed",
                f"error: transaction {item.tx} {'could not' if acting else 'cannot'} be "
                f"settled: {failed}; its journal stays incomplete",
            )
            continue
        result.say("info", "settled", item.summary(done=acting))
        for step in item.kept:
            if step.beside is not None:
                where = f"its earlier content {'is' if acting else 'would go'} in {step.beside}"
            else:
                where = "the transaction had created it"
            result.say(
                "warning",
                "kept",
                f"kept: {step.path} changed since transaction {item.tx} wrote it; "
                + where,
                step.path,
            )
    if not done.acted:
        result.say("info", "nothing_to_recover", "nothing to recover")
    if done.failed or (done.kept and not done.checked):
        result.ending(ExitCode.CONFIG)
    elif done.checked and done.acted:
        result.ending(ExitCode.DRIFT)
    return result


# information


def providers(project: Project) -> ProvidersReport:
    """The loaded providers in load order, the model overrides and the root data model."""
    check_permitted("providers")
    fingerprints = project.registry.fingerprints()
    info = project.root_model
    return ProvidersReport(
        providers=[
            ProviderInfo(
                name=p.name,
                origin=p.origin,
                type="code" if p.code else "declarative",
                fingerprint=fingerprints[p.name],
                kinds=sorted(p.manifest.kinds),
            )
            for p in project.registry.providers
        ],
        model_overrides=[
            ModelOverrideInfo(
                kind=kind,
                origins=list(o.origins),
                fingerprint=o.fingerprint,
                references=list(o.references),
            )
            for kind, o in sorted(project.model_overrides.items())
        ],
        data_model=(
            DataModelInfo(
                origin=info.origin,
                fingerprint=info.fingerprint,
                reference=info.reference,
            )
            if info is not None
            else None
        ),
    )


def list_kinds(project: Project) -> RecordKinds:
    """Every registered kind, provider kinds included, one entry per document part a name
    selects, with the agent tool that renders it (0.1.0:S0013)."""
    check_permitted("list_record_kinds")
    legacy: dict[tuple[str, str], str] = {}
    for tool, name in LEGACY_RENDER_TOOLS.items():
        spec, part = project.registry.lookup(name)
        if spec.provider == LEGACY_PROVIDER:
            legacy[(spec.name, part)] = tool
    kinds = []
    for spec in sorted(project.registry.kinds.values(), key=lambda s: s.name):
        parts: list[Part] = ["records"]
        if spec.core_model is not None:
            parts.append("core_document")
        for part in parts:
            names = [a for a, p in spec.aliases.items() if p == part]
            if part == "records":
                names.insert(0, spec.name)
            if not names:
                continue  # a core no name selects
            kinds.append(
                RecordKind(
                    name=names[0],
                    kind=spec.name,
                    part=part,
                    aliases=names[1:],
                    provider=spec.provider,
                    render_tool=legacy.get((spec.name, part), "render_record"),
                )
            )
    return RecordKinds(kinds=kinds)


def _part_of(project: Project, kind: str, record: Any) -> Part:
    """The part a record of the project has: its kind's core document, or a record."""
    section = project.sections.get(kind)
    return (
        "core_document" if section is not None and section.core is record else "records"
    )


def list_records(project: Project, kind: str | None = None) -> RecordList:
    """The project's records and core documents, by kind, then ID; with `kind` (a kind or
    alias), only those of that kind."""
    check_permitted("list_records")
    wanted = project.registry.lookup(kind)[0].name if kind is not None else None
    found = []
    for record_id, (name, record) in sorted(
        project.records.items(), key=lambda item: (item[1][0], item[0])
    ):
        if wanted is not None and name != wanted:
            continue
        title = getattr(record, "title", None)
        try:
            path: str | None = relative(
                project.root, project.document_path(name, record)
            )
        except ConfigError:
            path = None  # a record whose ID names no valid file name
        found.append(
            RecordInfo(
                kind=name,
                part=_part_of(project, name, record),
                id=record_id,
                uuid=record.uuid,
                title=str(title) if title is not None else None,
                path=path,
            )
        )
    return RecordList(records=found)


def get_record(project: Project, record_id: str) -> RenderedRecord:
    """One record or core document of the project by its ID (bare or absolute) or `uuid`,
    with its document rendered in memory as `build` would write it; nothing is written.
    """
    check_permitted("get_record")
    resolved = project.resolve_id(record_id)
    if resolved not in project.records:
        raise ConfigError(f"Unknown record ID {record_id}")
    kind, record = project.records[resolved]
    part = _part_of(project, kind, record)
    return _rendered_result(
        project, _render_validated(project, kind, part, record), None
    )


def explain(project: Project, record_id: str) -> ExplainReport:
    """The digest parts of a record's documents that moved since the lock."""
    check_permitted("explain")
    resolved = project.resolve_id(record_id)
    return ExplainReport(id=resolved, lines=explain_record(project, resolved))


def doctor(
    data: Path | None = None,
    *,
    overrides: Mapping[str, Any] | None = None,
    root: RootOptions | None = None,
    loaded: Callable[[Project], None] | None = None,
) -> DoctorReport:
    """Check the project found from `data` and `root` (as `Project.load` finds it), with the
    run's `--set` overrides: configuration problems end with exit 1, record data problems with
    exit 2. Unlike the other operations it loads the project itself, since a project that does
    not load is one of its findings; `loaded` is called with it once it has loaded."""
    check_permitted("doctor")
    report = diagnose(data, overrides=overrides, root=root, loaded=loaded)
    result = DoctorReport(
        notes=report.notes,
        problems=report.problems,
        input_problems=report.input_problems,
    )
    if report.problems:
        result.ending(ExitCode.CONFIG)
    elif report.input_problems:
        result.ending(ExitCode.INPUT)
    return result
