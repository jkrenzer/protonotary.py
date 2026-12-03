"""The proposal operations: `propose`, `proposals`, `apply` (0.1.0:S0012, 0.1.0:S0011).

`propose` stages a change set in the state tree instead of writing it: what `build` would write,
one record written into the data with the documents, core index and lock it changes, or the
removal of a record. `apply` applies a proposal while its bases hold; `proposals` lists, shows
and discards them. Like every operation they return result models and never print.
"""

import difflib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..api import Model
from ..build import BuildResult, prepare
from ..datawrite import DataEdit, delete_record, write_record
from ..errors import ConfigError, ExitCode, InputError, ProtonotaryError
from ..paths import confine, relative
from ..project import Project
from ..results import (
    BuildReport,
    DiscardReport,
    DocumentStatus,
    FileDiff,
    LockStatus,
    Message,
    ProposalDetail,
    ProposalList,
    ProposalOperation,
    ProposalSummary,
    ProposeReport,
)
from ..write import ChangeSet, Pipeline, Store
from ..write.proposals import Proposal, Proposals
from .tiers import check_permitted


def _proposals(project: Project, store: Store | None = None) -> Proposals:
    return Proposals(Pipeline(project.root, project.state_dir, store))


def _summary(
    proposals: Proposals,
    proposal: Proposal,
    model: type[ProposalSummary] = ProposalSummary,
    **extra: Any,
) -> Any:
    return model(
        id=proposal.id,
        created=proposal.created,
        source=proposal.source,
        command=proposal.command,
        summary=proposal.summary,
        stale=bool(proposals.moved(proposal)),
        operations=[
            ProposalOperation(op=o.op, path=o.path, base=o.base, after=o.after)
            for o in proposal.operations
        ],
        **extra,
    )


# propose


def _build_summary(built: BuildResult) -> str:
    counts: dict[str, int] = {}
    for _, status in built.statuses:
        if status in ("new", "changed", "modified", "removed"):
            counts[status] = counts.get(status, 0) + 1
    parts = [f"{n} {status}" for status, n in counts.items()]
    if built.uuids:
        parts.append(f"{len(built.uuids)} uuid(s) filled in")
    if built.lock_changed:
        parts.append("lock")
    return ", ".join(parts) or "nothing"


def _stage(
    proposals: Proposals,
    changes: ChangeSet,
    *,
    source: str,
    command: str,
    summary: str,
) -> ProposeReport:
    staged = proposals.stage(changes, source=source, command=command, summary=summary)
    if staged is None:
        result = ProposeReport(proposal=None)
        result.say(
            "info", "nothing_to_propose", "nothing to change; no proposal staged"
        )
        return result
    result = ProposeReport(proposal=_summary(proposals, staged))
    result.say(
        "info",
        "staged",
        f"staged proposal {staged.id}: {summary}. Review it with `protonotary proposals "
        f"--show {staged.id}`, apply it with `protonotary apply {staged.id}`",
    )
    return result


def propose_build(
    project: Project, *, source: str = "cli", store: Store | None = None
) -> ProposeReport:
    """Stage exactly what `build` would write (data files that get missing `uuid`s,
    documents, orphan deletes, lock, snapshot) as one proposal; none when nothing would
    change. Exit 7 while a journal is incomplete.
    """
    check_permitted("propose")
    proposals = _proposals(project, store)
    built = prepare(project, proposals.pipeline)
    result = _stage(
        proposals,
        built.changes,
        source=source,
        command="propose",
        summary=f"build: {_build_summary(built)}",
    )
    _filled(result, built)
    return result


def _filled(result: ProposeReport, built: BuildResult) -> None:
    if built.uuids and result.proposal is not None:
        result.say("info", "uuids_filled", built.uuids_text())


def _reformatted(result: ProposeReport, edit: DataEdit) -> None:
    if edit.reformatted:
        result.say(
            "warning",
            "data_reformatted",
            f"warning: {edit.rel} does not survive the YAML round trip unchanged; the "
            "proposal rewrites more of it than the record. Check its diff",
            edit.rel,
        )


def propose_record(
    project: Project,
    kind: str,
    raw: Any,
    *,
    source: str = "cli",
    store: Store | None = None,
) -> ProposeReport:
    """Validate one record of `kind` (a kind or alias), write it into the data (replacing the
    record of its ID, or the kind's core), plan a build on that data and stage the data file
    with the documents, core index and lock it changes as one proposal (0.1.0:S0012). A
    record failing its model, or data that no longer validates (a dangling reference, a
    duplicate ID), exits 2 before anything is staged."""
    check_permitted("propose")
    proposals = _proposals(project, store)
    proposals.pipeline.refuse_if_incomplete()
    spec, part = project.registry.lookup(kind)
    model = spec.model_for(part)
    try:
        record = model.model_validate(model.model_load(raw))
    except ValidationError as exc:
        raise InputError.from_validation(exc, model) from exc
    record = _keep_uuid(project, spec.name, part, record)
    edit, action = write_record(project, spec.name, part, record)
    proposed = project.reload({edit.path: edit.after.decode("utf-8")})
    built = prepare(proposed, proposals.pipeline, data=[edit])
    what = "core " if part == "core_document" else ""
    result = _stage(
        proposals,
        built.changes,
        source=source,
        command=f"propose {spec.name}",
        summary=f"{'add' if action == 'added' else 'replace'} {what}{record.id} "
        f"({spec.name}): {_build_summary(built)}",
    )
    _filled(result, built)
    _reformatted(result, edit)
    return result


def _keep_uuid(project: Project, kind: str, part: str, record: Model) -> Model:
    """`record` with the `uuid` of the item it replaces when it gives none: a replaced
    record stays the same item (0.1.0:D0058). A record that gives another `uuid` than the
    one it replaces is left as it is; the lock check refuses it."""
    if record.uuid is not None:
        return record
    section = project.sections.get(kind)
    if part == "core_document":
        current = section.core if section is not None else None
    else:
        found = project.records.get(record.id)
        current = found[1] if found is not None and found[0] == kind else None
    if current is None or current.uuid is None:
        return record
    # TODO(jörn): a replacement without `uuid` keeps the replaced item's uuid; confirm.
    return record.model_copy(update={"uuid": current.uuid})


def propose_delete(
    project: Project,
    record_id: str,
    *,
    source: str = "cli",
    store: Store | None = None,
) -> ProposeReport:
    """Stage removing a record from its data file together with its documents, the core
    index and the lock, as one proposal. A record other records still refer to exits 2, like
    a dangling reference, before anything is staged; an unknown ID or a core exits 1."""
    check_permitted("propose")
    proposals = _proposals(project, store)
    proposals.pipeline.refuse_if_incomplete()
    resolved = project.resolve_id(record_id)
    edit, kind = delete_record(project, resolved)
    try:
        proposed = project.reload({edit.path: edit.after.decode("utf-8")})
    except InputError as exc:
        raise InputError(
            f"{resolved} cannot be deleted: the data without it is invalid. Remove the "
            f"references to it first.\n{exc}"
        ) from exc
    built = prepare(proposed, proposals.pipeline, data=[edit])
    result = _stage(
        proposals,
        built.changes,
        source=source,
        command=f"propose --delete {resolved}",
        summary=f"delete {resolved} ({kind}): {_build_summary(built)}",
    )
    _filled(result, built)
    _reformatted(result, edit)
    return result


# proposals


def list_proposals(project: Project, *, store: Store | None = None) -> ProposalList:
    """The pending proposals, oldest first, each `ready` or `stale`."""
    check_permitted("list_proposals")
    proposals = _proposals(project, store)
    return ProposalList(
        proposals=[_summary(proposals, proposals.load(i)) for i in proposals.ids()]
    )


def _text(data: bytes | None) -> list[str] | None:
    if data is None:
        return []
    try:
        return data.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return None


def show_proposal(
    project: Project, proposal_id: str, *, store: Store | None = None
) -> ProposalDetail:
    """A proposal with a unified diff per file, from the file now to the staged bytes."""
    check_permitted("show_proposal")
    proposals = _proposals(project, store)
    proposal = proposals.load(proposal_id)
    diffs = []
    for operation in proposal.operations:
        now = proposals.current(operation)
        staged = (
            proposals.staged_bytes(proposal, operation)
            if operation.op == "write"
            else None
        )
        before, after = _text(now), _text(staged)
        text = None
        if before is not None and after is not None:
            text = "".join(
                _terminated(
                    difflib.unified_diff(
                        before,
                        after,
                        fromfile=(
                            f"a/{operation.path}" if now is not None else "/dev/null"
                        ),
                        tofile=(
                            f"b/{operation.path}" if staged is not None else "/dev/null"
                        ),
                    )
                )
            )
        diffs.append(FileDiff(path=operation.path, diff=text))
    return _summary(proposals, proposal, ProposalDetail, diffs=diffs)


def _terminated(lines: Iterable[str]) -> Iterable[str]:
    """Diff lines, each ending in a newline; a last line without one is marked as `diff`
    marks it."""
    for line in lines:
        if line.endswith("\n"):
            yield line
        else:
            yield line + "\n\\ No newline at end of file\n"


def discard_proposal(
    project: Project,
    proposal_id: str,
    *,
    check: bool = False,
    store: Store | None = None,
) -> DiscardReport:
    """Remove a proposal, also an unfinished staging; with `check`, remove nothing and end
    with exit 3. An unknown ID exits 1."""
    check_permitted("discard_proposal")
    proposals = _proposals(project, store)
    if check:
        if not proposals.exists(proposal_id):
            proposals.discard(proposal_id)  # raises: unknown proposal
        result = DiscardReport(id=proposal_id, checked=True)
        result.ending(ExitCode.DRIFT)
        return result
    proposals.discard(proposal_id)
    return DiscardReport(id=proposal_id, checked=False)


# apply


def _lock_rel(project: Project) -> str:
    return relative(
        project.root, confine(project.root, project.config.lock, setting="lock")
    )


def apply(
    project: Project,
    proposal_id: str | None = None,
    *,
    check: bool = False,
    store: Store | None = None,
) -> BuildReport:
    """Apply a proposal while its bases hold, as one journalled transaction, and remove it;
    without an ID the only pending one (exit 1 with none or several). A stale proposal exits
    7, as does an incomplete journal or a held lock; with `check`, write nothing and end with
    exit 3."""
    check_permitted("apply")
    proposals = _proposals(project, store)
    pipeline = proposals.pipeline
    pipeline.refuse_if_incomplete()
    if proposal_id is None:
        pending = proposals.ids()
        if len(pending) != 1:
            raise ConfigError(
                "apply without an ID applies the only pending proposal; "
                + (
                    f"{len(pending)} are pending: {', '.join(pending)}. Name one"
                    if pending
                    else "none is pending"
                )
            )
        proposal_id = pending[0]
    proposal = proposals.load(proposal_id)
    changes = proposals.change_set(proposal)
    lock_rel = _lock_rel(project)
    documents = []
    lock_status = "unchanged"
    for operation in proposal.operations:
        if operation.path == lock_rel:
            lock_status = "stale" if check else "updated"
            continue
        status = (
            "removed"
            if operation.op == "delete"
            else ("new" if operation.base is None else "changed")
        )
        documents.append(DocumentStatus(status=status, path=operation.path))
    result = BuildReport(
        checked=check,
        documents=documents,
        lock=LockStatus(status=lock_status, path=lock_rel),  # type: ignore[arg-type]
        degradations=[],
    )
    if check:
        result.ending(ExitCode.DRIFT)
        return result
    result.transaction = proposals.apply_changes(
        proposal, changes, command=f"apply {proposal.id}"
    )
    result.messages.extend(pending_messages(project, changes, check=False, store=store))
    return result


# pending proposals, for build and apply


def pending_messages(
    project: Project,
    changes: ChangeSet,
    *,
    check: bool,
    store: Store | None = None,
) -> list[Message]:
    """Warnings while proposals are pending: one naming them, and one per proposal that
    `changes` (a build's or an applied proposal's) makes stale (0.1.0:S0012). Empty when the
    state tree cannot be read; the writing commands report that themselves."""
    proposals = _proposals(project, store)
    try:
        loaded = [proposals.load(i) for i in proposals.ids()]
        stale = {p.id for p in loaded if proposals.moved(p)}
    except (OSError, ProtonotaryError):
        return []
    if not loaded:
        return []
    root = proposals.pipeline.root
    planned = {_rel(root, o.path): (o.base, o.after) for o in changes}
    messages = [
        Message(
            level="warning",
            code="pending_proposals",
            text=f"warning: {len(loaded)} proposal(s) pending: "
            + ", ".join(
                f"{p.id} ({'stale' if p.id in stale else 'ready'})" for p in loaded
            )
            + "; list them with `protonotary proposals`",
        )
    ]
    for proposal in loaded:
        hit = [
            o.path
            for o in proposal.operations
            if o.path in planned
            and planned[o.path][0] == o.base
            and planned[o.path][1] != o.base
        ]
        if hit:
            verb = "would make" if check else "made"
            messages.append(
                Message(
                    level="warning",
                    code="made_stale",
                    text=f"warning: this change {verb} proposal {proposal.id} stale "
                    f"({', '.join(hit)}); discard it with `protonotary proposals --discard "
                    f"{proposal.id}`",
                )
            )
    return messages


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
