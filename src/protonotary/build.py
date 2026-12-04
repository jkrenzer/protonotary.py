"""Planning and running a build, incrementally against the lock.

Every document protonotary owns is planned with its digest parts. A document is rendered
again when its `input_hash` moved, when it has no lock entry, or when the file on disk no
longer matches the bytes the lock says were written. Otherwise its rendering is skipped. A
cold lock and an incremental build therefore produce the same bytes.

Documents in the lock that the plan no longer produces are orphans: removed when the file is
still what protonotary wrote, reported and left alone when someone changed it.
"""

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from . import identity
from .api import Degradation, Model
from .canonical import digest, digest_of, is_current
from .datawrite import DataEdit
from .errors import ConfigError, InputError
from .hashing import (
    PARTS,
    DocumentInputs,
    Environment,
    document_inputs,
    renderer_version,
)
from .lock import (
    LOCK_API_VERSION,
    Lock,
    LockApi,
    LockDegradation,
    LockDocument,
    LockEnvironment,
    LockProvider,
    read_lock,
    read_lock_paths,
)
from .paths import confine, inside, relative, template_suffix
from .project import Project
from .rendering import render_document
from .write import ChangeSet, Pipeline, Store

logger = logging.getLogger(__name__)

Status = Literal[
    "new", "changed", "modified", "unchanged", "removed", "orphan", "untracked"
]
"""`orphan`: in the lock, produced by no record, edited or not provably unchanged, so kept.
`untracked`: in a kind's output folder, named like its documents, known to no lock; kept."""

SNAPSHOT_KIND = "_snapshot"


@dataclass
class PlannedDocument:
    """One document the build owns."""

    path: Path
    rel: str
    kind: str
    part: str
    record: Model | None
    template: str | None
    inputs: DocumentInputs
    sources: list[str]

    @property
    def id(self) -> str:
        return self.record.id if self.record is not None else SNAPSHOT_KIND


@dataclass
class BuildResult:
    """What a build found and, unless checking, did."""

    statuses: list[tuple[str, Status]]
    lock_changed: bool
    degradations: list[Degradation]
    # Kept because their kind's data file is missing; reported once per kind at INFO
    # (0.1.0:D0019), so the per-document untracked warning is not repeated for them.
    kept_for_missing_data: frozenset[str] = frozenset()
    changes: ChangeSet = field(default_factory=ChangeSet)
    """What the build writes, or would write: documents and the snapshot, deletes, the lock."""
    transaction: str | None = None
    """The write transaction's ID; `None` under `check` or when nothing was written."""
    uuids: list[tuple[str, str]] = field(default_factory=list)
    """`(kind.id, uuid)` of every item the build gave a `uuid` (0.1.0:D0058)."""
    data_files: list[str] = field(default_factory=list)
    """The data files the build writes, relative to the project root."""
    reformatted: list[str] = field(default_factory=list)
    """Those of them the YAML round trip cannot keep in their form: they change beyond the
    `uuid`s."""

    def uuids_text(self) -> str:
        """What a build or proposal says about the `uuid`s it filled in (0.1.0:D0058)."""
        labels = [label for label, _ in self.uuids]
        shown = ", ".join(labels[: identity.SHOWN])
        rest = len(labels) - identity.SHOWN
        return (
            f"gave {len(labels)} item(s) a uuid, written into "
            f"{', '.join(self.data_files)}: {shown}"
            + (f" and {rest} more" if rest > 0 else "")
        )

    @property
    def drift(self) -> bool:
        """Whether the build changes (or would change) anything; untracked files never count,
        since protonotary does not own them."""
        return self.lock_changed or any(
            s not in ("unchanged", "untracked") for _, s in self.statuses
        )


@dataclass
class Plan:
    documents: list[PlannedDocument]
    environment: Environment
    lock_path: Path
    snapshot: str | None = None
    rendered: dict[str, str] = field(default_factory=dict)
    cli_overrides: dict[str, Any] = field(default_factory=dict)


def plan(project: Project) -> Plan:
    """Every document of the project with its digest parts. Files read while planning
    (templates, fingerprinted code) join the project's `read_files`."""
    with project.reading():
        result = _plan(project)
    _check_outputs(project, result)
    return result


def _plan(project: Project) -> Plan:
    environment = Environment.of(project)
    documents: list[PlannedDocument] = []
    seen: dict[str, str] = {}
    tree = project.tree
    for kind, section in sorted(project.sections.items()):
        spec = project.registry.kinds[kind]
        for part, record in section.documents():
            template = spec.template(part)  # type: ignore[arg-type]
            path = project.document_path(kind, record)
            rel = relative(project.root, path)
            if rel in seen:
                raise ConfigError(
                    f"{record.id} and {seen[rel]} would both be written to {rel}"
                )
            seen[rel] = record.id
            sources = []
            if tree is not None:
                origin = tree.record_origins.get((kind, record.id))
                sources = (
                    [origin] if origin else list(tree.section_origins.get(kind, []))
                )
            documents.append(
                PlannedDocument(
                    path=path,
                    rel=rel,
                    kind=kind,
                    part=part,
                    record=record,
                    template=template,
                    inputs=document_inputs(project, environment, record, template),
                    sources=sources,
                )
            )
    result = Plan(
        documents=documents,
        environment=environment,
        lock_path=confine(project.root, project.config.lock, setting="lock"),
        cli_overrides=dict(project.cli_overrides),
    )
    if project.config.snapshot:
        result.snapshot = _plan_snapshot(project, environment, documents)
    return result


def _check_outputs(project: Project, built: Plan) -> None:
    """Refuse a lock or snapshot path that is also a file the load reads (data, config,
    provider manifest, Python file, template: `Project.input_files`), a document the plan or
    the lock names, or the other output: the build would overwrite it (0.1.0:D0052). Checked
    after planning, so before any write and under `--check` too, with `--set` applied. Paths
    compare as resolved and case-folded, so a layout that collides only on a
    case-insensitive file system is refused as well."""
    outputs = [("lock", built.lock_path)]
    outputs += [
        ("snapshot", document.path)
        for document in built.documents
        if document.kind == SNAPSHOT_KIND
    ]
    claims = project.input_files()
    claims += [
        (f"the document of {document.id}", document.path)
        for document in built.documents
        if document.kind != SNAPSHOT_KIND
    ]
    old = read_lock(built.lock_path)
    tracked = (
        {rel: entry.kind for rel, entry in old.documents.items()}
        if old is not None
        else dict.fromkeys(read_lock_paths(built.lock_path))
    )
    for setting, path in outputs:
        others = [*claims, *[(f"the {o[0]}", o[1]) for o in outputs if o[0] != setting]]
        others += [
            ("a document the lock lists", (project.root / rel).resolve())
            for rel, kind in tracked.items()
            # the snapshot's own earlier entry is the file it rewrites
            if not (
                setting == "snapshot"
                and kind in (SNAPSHOT_KIND, None)
                and _same_file(project.root / rel, path)
            )
        ]
        for label, other in others:
            if _same_file(path, other):
                raise ConfigError(
                    f"{setting}: {relative(project.root, path)} is also {label}, which the "
                    f"build would overwrite. Give {setting} a path of its own"
                )


def _same_file(left: Path, right: Path) -> bool:
    left, right = left.resolve(), right.resolve()
    if str(left).casefold() == str(right).casefold():
        return True
    try:
        return left.exists() and right.exists() and left.samefile(right)
    except OSError:
        return False


def _plan_snapshot(
    project: Project, environment: Environment, documents: list[PlannedDocument]
) -> str:
    path = confine(project.root, project.config.snapshot, setting="snapshot")
    data = {
        kind: {
            **(
                {"core": section.core.model_canonicalize()}
                if section.core is not None
                else {}
            ),
            "records": [record.model_canonicalize() for record in section.records],
        }
        for kind, section in sorted(project.sections.items())
    }
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    parts = {name: digest_of(None) for name in PARTS}
    parts.update(data=digest_of(data), config=environment.config, api=environment.api)
    rel = relative(project.root, path)
    documents.append(
        PlannedDocument(
            path=path,
            rel=rel,
            kind=SNAPSHOT_KIND,
            part=SNAPSHOT_KIND,
            record=None,
            template=None,
            inputs=DocumentInputs(parts=parts),
            sources=list(project.tree.files if project.tree else []),
        )
    )
    return text


def render(project: Project, document: PlannedDocument, built: Plan) -> str:
    """The document's text."""
    if document.record is None:
        assert built.snapshot is not None
        return built.snapshot
    assert document.template is not None
    return render_document(
        document.record,
        document.template,
        registry=project.registry,
        formatter=project.formatter(),
        context=project.format_context(),
        data_hash=document.inputs.parts["data"],
        refs=project.ref_context(document.record),
        extras=project.template_extras(document.record),
    )


def run(
    project: Project,
    *,
    check: bool = False,
    strict: bool = False,
    store: Store | None = None,
) -> BuildResult:
    """Build every document; with `check`, write nothing and only report. The writes go
    through the project's write pipeline as one transaction (0.1.0:S0012): data files that
    get missing `uuid`s, documents and the snapshot, then deletes, then the lock. `check` and
    `strict` expect complete data: an item without `uuid` exits 2 (0.1.0:D0060). `store`
    replaces the file system, for tests.
    """
    pipeline = Pipeline(project.root, project.state_dir, store)
    options = [name for name, on in (("--check", check), ("--strict", strict)) if on]
    complete = f"build {' '.join(options)}" if options else None
    result = prepare(project, pipeline, complete=complete)
    if not check:
        result.transaction = pipeline.apply(result.changes, command="build")
    return result


def prepare(
    project: Project,
    pipeline: Pipeline | None = None,
    *,
    data: Sequence[DataEdit] = (),
    complete: str | None = None,
) -> BuildResult:
    """Plan the build and the change set that carries it out, writing nothing: what `build`
    applies and `propose` stages (0.1.0:S0012). Exit 7 while an earlier write is incomplete.

    `project` was loaded with the data-file edits `data` overlaid; they lead the change set.
    The data must keep the identity the lock recorded, else exit 2 (0.1.0:D0058). Items
    without `uuid` get one, written into their data files in the same change set, unless
    `complete` names the command that expects complete data (`build --check`): then they
    exit 2 (0.1.0:D0060).
    """
    pipeline = pipeline or Pipeline(project.root, project.state_dir)
    pipeline.refuse_if_incomplete()
    filled = _identified(project, data, complete)
    project = filled.project
    built = plan(project)
    old = read_lock(built.lock_path)
    old_documents = old.documents if old else {}
    statuses: list[tuple[str, Status]] = []
    changes = ChangeSet()
    for edit in filled.edits:
        if edit.changed:
            changes.write(edit.path, edit.after, _digest_or_none(edit.before))
    entries: dict[str, LockDocument] = {}
    for document in built.documents:
        entry = old_documents.get(document.rel)
        on_disk = document.path.read_bytes() if document.path.is_file() else None
        current = (
            entry is not None
            and entry.input_hash == document.inputs.input_hash
            and is_current(entry.output)
        )
        if current and on_disk is not None and digest(_lf(on_disk)) == entry.output:
            output = entry.output
            status: Status = "unchanged"
        else:
            content = render(project, document, built).encode("utf-8")
            output = digest(content)
            if on_disk is not None and _lf(on_disk) == _lf(content):
                status = "unchanged"
            else:
                status = (
                    "new"
                    if on_disk is None
                    else ("changed" if not current else "modified")
                )
                changes.write(document.path, content, _digest_or_none(on_disk))
        statuses.append((document.rel, status))
        entries[document.rel] = _lock_entry(document, output)
    kept_for_missing_data = _settle_leftovers(
        project, built, old, entries, statuses, changes
    )
    degradations = _unique(built.environment.degradations)
    lock = _lock(project, built, entries, degradations)
    old_bytes = built.lock_path.read_bytes() if built.lock_path.is_file() else None
    # Compared as text with universal newlines, as before the pipeline: a lock checked out
    # with CRLF is not rewritten for its line endings alone.
    lock_changed = old_bytes is None or lock.text() != _universal_text(old_bytes)
    if lock_changed:
        changes.write(
            built.lock_path, lock.text().encode("utf-8"), _digest_or_none(old_bytes)
        )
    return BuildResult(
        statuses=statuses,
        lock_changed=lock_changed,
        degradations=degradations,
        kept_for_missing_data=kept_for_missing_data,
        changes=changes,
        uuids=filled.items,
        data_files=[edit.rel for edit in filled.edits if edit.changed],
        reformatted=[e.rel for e in filled.edits if e.changed and e.reformatted],
    )


def _identified(
    project: Project, data: Sequence[DataEdit], complete: str | None
) -> identity.Filled:
    """Check the data against the identity the lock recorded, then fill in missing `uuid`s,
    or refuse them when `complete` names a command that expects complete data."""
    lock_path = confine(project.root, project.config.lock, setting="lock")
    identity.check_lock(project, read_lock(lock_path))
    if complete is None:
        return identity.fill(project, data)
    absent = identity.missing(project)
    if absent:
        raise InputError(identity.missing_message(absent, command=complete))
    return identity.Filled(project, list(data))


def untracked_by_kind(project: Project, known: set[str]) -> list[tuple[str, str]]:
    """Files in a kind's output folder named like that kind's documents (`<ID>…<suffix>`, the
    ID matching the kind's pattern) that neither the plan nor any lock knows, each with its
    kind."""
    found: list[tuple[str, str]] = []
    for kind, spec in sorted(project.registry.kinds.items()):
        pattern = spec.id_pattern
        folder = confine(project.root, spec.folder, setting=f"kinds.{kind}.folder")
        if pattern is None or not folder.is_dir():
            continue
        suffix = template_suffix(spec.templates.records)
        for path in sorted(folder.iterdir()):
            if not path.is_file() or not path.name.endswith(suffix):
                continue
            if inside(project.root, path) is None:
                continue  # a symlink leading out of the project is nothing protonotary's
            record_id = path.name.removesuffix(suffix).split("-", 1)[0]
            rel = relative(project.root, path)
            if pattern.fullmatch(record_id) and rel not in known:
                found.append((kind, rel))
    return found


def _settle_leftovers(
    project: Project,
    built: Plan,
    old: Lock | None,
    entries: dict[str, LockDocument],
    statuses: list[tuple[str, Status]],
    changes: ChangeSet,
) -> frozenset[str]:
    """Documents the plan no longer produces: remove what protonotary provably wrote, keep the
    rest as orphans, and report files named like documents that nothing knows as untracked.
    A kind whose data file is missing keeps all its documents and is reported at INFO, not
    as a degradation (0.1.0:D0019). Returns the documents kept on that basis."""
    old_documents = old.documents if old else {}
    missing = dict(project.tree.missing_kind_data) if project.tree is not None else {}
    guarded: dict[str, list[str]] = {}
    for rel, entry in sorted(old_documents.items()):
        if rel in entries:
            continue
        path = confine(project.root, rel, setting="lock document")
        if entry.kind in missing and path.is_file():
            # The kind's data file is missing: never delete its documents on that basis.
            statuses.append((rel, "orphan"))
            guarded.setdefault(entry.kind, []).append(rel)
        elif path.is_file():
            on_disk = path.read_bytes()
            if digest(_lf(on_disk)) == entry.output:
                statuses.append((rel, "removed"))
                changes.delete(path, digest(on_disk))
            else:
                statuses.append((rel, "orphan"))
    stale = (
        read_lock_paths(built.lock_path)
        if old is None and built.lock_path.is_file()
        else set()
    )
    for rel in sorted(stale - set(entries)):
        # A lock that could not be used still names what it wrote; never trusted, so
        # the file is reported and kept rather than deleted.
        if confine(project.root, rel, setting="lock document").is_file():
            statuses.append((rel, "orphan"))
    known = set(entries) | set(old_documents) | stale
    for kind, rel in untracked_by_kind(project, known):
        statuses.append((rel, "untracked"))
        if kind in missing:
            guarded.setdefault(kind, []).append(rel)
    for kind, rels in sorted(guarded.items()):
        logger.info(
            "kinds.%s.data names %s, which does not exist, but %d document(s) of the kind "
            "do; they are kept, not deleted. Check the path, or delete the documents "
            "yourself if the kind has no data any more",
            kind,
            missing[kind],
            len(rels),
        )
    return frozenset(rel for rels in guarded.values() for rel in rels)


def _lf(data: bytes) -> bytes:
    """`data` with CRLF line endings read as LF. A document is compared this way, so a
    checkout that converts line endings (`core.autocrlf`) neither counts as an edit nor gets
    every document rewritten; it is left with its line endings."""
    return data.replace(b"\r\n", b"\n")


def _digest_or_none(data: bytes | None) -> str | None:
    return digest(data) if data is not None else None


def _universal_text(data: bytes) -> str | None:
    """UTF-8 text with every line ending read as LF, as `Path.read_text` reads it; `None`
    for bytes that are not UTF-8, which `read_lock` ignored as well: the lock is rewritten.
    """
    try:
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError:
        return None


def _unique(degradations: list[Degradation]) -> list[Degradation]:
    return sorted(set(degradations), key=lambda d: (d.code, d.subject, d.message))


def _lock_entry(document: PlannedDocument, output: str) -> LockDocument:
    return LockDocument(
        id=document.id,
        uuid=document.record.uuid if document.record is not None else None,
        kind=document.kind,
        part=document.part,
        data_hash=document.inputs.parts["data"],
        input_hash=document.inputs.input_hash,
        parts=document.inputs.parts,
        output=output,
        sources=document.sources,
    )


def _lock(
    project: Project,
    built: Plan,
    entries: dict[str, LockDocument],
    degradations: list[Degradation],
) -> Lock:
    environment = built.environment
    providers = [
        LockProvider(
            name=provider.name,
            origin=provider.origin,
            type="code" if provider.code else "declarative",
            fingerprint=environment.fingerprints[provider.name],
            kinds=sorted(provider.manifest.kinds),
        )
        for provider in project.registry.providers
    ]
    if project.root_model is not None:
        providers.append(
            LockProvider(
                name="data_model",
                origin=project.root_model.origin,
                type="code",
                fingerprint=project.root_model.fingerprint,
                kinds=sorted(project.sections),
            )
        )
    return Lock(
        api=LockApi(version=LOCK_API_VERSION, kind="protonotary_lock"),
        renderer=renderer_version(),
        cli_overrides=dict(project.cli_overrides),
        environment=LockEnvironment(
            api=environment.api,
            config=environment.config,
            providers=environment.providers_digest,
            fingerprints=environment.fingerprints,
        ),
        providers=providers,
        degradations=[
            LockDegradation(code=d.code, subject=d.subject, message=d.message)
            for d in degradations
        ],
        documents=dict(sorted(entries.items())),
    )


# Explain


def explain(project: Project, record_id: str) -> list[str]:
    """Lines naming, per document of `record_id`, the digest parts that moved since the lock."""
    built = plan(project)
    old = read_lock(built.lock_path)
    documents = [d for d in built.documents if d.id == record_id]
    if not documents:
        gone = _explain_lock_only(record_id, built, old)
        if gone:
            return gone
        known = sorted({d.id for d in built.documents} - {SNAPSHOT_KIND})
        raise ConfigError(f"No document for {record_id}; known IDs: {', '.join(known)}")
    lines: list[str] = []
    for document in documents:
        lines.append(f"{document.rel} ({document.kind}, {document.part})")
        lines.append(f"  sources: {', '.join(document.sources) or '-'}")
        entry = old.documents.get(document.rel) if old else None
        if entry is None:
            lines.append("  not in the lock: rendered as new")
            lines += _explain_renamed(document, old)
            continue
        if entry.sources != document.sources:
            lines.append(f"  sources moved from {', '.join(entry.sources) or '-'}")
        moved = [p for p in PARTS if entry.parts.get(p) != document.inputs.parts.get(p)]
        if not moved:
            lines.append("  unchanged: every digest part matches the lock")
        for name in moved:
            lines.append(f"  {name}: {_explain_part(name, old, built)}")
    return lines


def _explain_renamed(document: PlannedDocument, old: Lock | None) -> list[str]:
    """Where the lock knows the same item, by its `uuid`, under another ID or path: an ID
    change that keeps the `uuid` is an edit, the old document an orphan (0.1.0:D0058).
    """
    record_uuid = document.record.uuid if document.record is not None else None
    if old is None or record_uuid is None:
        return []
    return [
        f"  same item (uuid {record_uuid}) as {entry.id} in the lock; its document {rel} "
        "is now an orphan"
        for rel, entry in sorted(old.documents.items())
        if entry.uuid == record_uuid and rel != document.rel
    ]


def _explain_lock_only(record_id: str, built: Plan, old: Lock | None) -> list[str]:
    """For an ID only the lock knows: its documents are orphans; where the same `uuid` now
    has another ID, name it (0.1.0:D0058, 0.1.0:D0062)."""
    if old is None:
        return []
    by_uuid = {
        d.record.uuid: d.id
        for d in built.documents
        if d.record is not None and d.record.uuid is not None
    }
    lines: list[str] = []
    for rel, entry in sorted(old.documents.items()):
        if entry.id != record_id:
            continue
        lines.append(f"{rel} ({entry.kind}, {entry.part})")
        lines.append("  in the lock only: no record produces it, so it is an orphan")
        now = by_uuid.get(entry.uuid) if entry.uuid is not None else None
        if now is not None and now != record_id:
            lines.append(f"  same item (uuid {entry.uuid}) is now {now}")
    return lines


def _explain_part(name: str, old: Lock | None, built: Plan) -> str:
    if name == "providers":
        return _explain_providers(old, built)
    if name == "config":
        return _explain_config(old, built)
    descriptions = {
        "data": "the record's own data changed",
        "refs": "something it reads of another record changed (a reference's declared "
        "`depends`, or a generated index)",
        "files": "a hashed file changed",
        "templates": "a template it uses changed",
        "meta": "the record-set version or the absolute-ID format changed",
        "api": "the data format or the renderer changed (protonotary's version or source, the "
        "Python version, or a library that shapes the output)",
    }
    return descriptions[name]


def _explain_providers(old: Lock | None, built: Plan) -> str:
    """Name which fingerprints moved (0.1.0:D0018: any of them rebuilds everything)."""
    before = old.environment.fingerprints if old is not None else {}
    after = built.environment.fingerprints
    details = [
        f"{_label(name)} {before.get(name, 'absent')} -> {after.get(name, 'absent')}"
        for name in sorted(set(before) | set(after))
        if before.get(name) != after.get(name)
    ]
    if (
        old is not None
        and old.environment.providers != built.environment.providers_digest
    ):
        details.append(
            "the provider set changed (a provider was added, removed or moved)"
        )
    return "; ".join(details) or "the provider set or a fingerprint changed"


def _label(name: str) -> str:
    kind, _, rest = name.partition(":")
    labels = {
        "model": "model override of kind",
        "code": "code",
        "schema": "model schema of kind",
    }
    return f"{labels[kind]} {rest}" if rest and kind in labels else f"provider {name}"


def _explain_config(old: Lock | None, built: Plan) -> str:
    """Name CLI overrides (0.1.0:D0034) when they differ between the lock and this run."""
    before = old.cli_overrides if old is not None else {}
    after = built.cli_overrides
    changed = sorted(
        k for k in set(before) | set(after) if before.get(k) != after.get(k)
    )
    if not changed:
        return "config/protonotary changed"
    details = [
        (
            f"{key} {before[key]!r} (lock) -> {after[key]!r}"
            if key in before and key in after
            else (
                f"{key}={before[key]!r} in the lock, none now"
                if key in before
                else f"{key}={after[key]!r} now, none in the lock"
            )
        )
        for key in changed
    ]
    return "config/protonotary changed: CLI override " + "; ".join(details)


__all__ = ["BuildResult", "PlannedDocument", "explain", "plan", "prepare", "run"]
