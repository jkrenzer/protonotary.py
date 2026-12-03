"""Record identity: every record's `uuid` (0.1.0:D0057, 0.1.0:D0058, 0.1.0:D0060).

A record's ID and its document's name may change; its `uuid` does not. This module finds the
items that still lack one, checks the data against the `uuid`s the lock recorded, and fills
in missing ones as data-file edits, which `propose` stages and `build` writes. The format and
uniqueness of `uuid` are checked when the project loads (`protonotary.project`).
"""

import uuid as uuid_module
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .api import Model
from .datawrite import DataEdit, write_records
from .errors import InputError
from .lock import Lock
from .project import Project

SHOWN = 10
"""How many items a message names before it only counts the rest."""

FILL_COMMANDS = (
    "`protonotary propose` and `protonotary apply` fill them in, or `protonotary build`"
)


@dataclass(frozen=True)
class Missing:
    """An item of the project without `uuid`."""

    kind: str
    part: str
    record: Model

    @property
    def label(self) -> str:
        return f"{self.kind}.{self.record.id}"


@dataclass
class Filled:
    """The project after filling in missing `uuid`s, and the data-file edits that do it."""

    project: Project
    edits: list[DataEdit] = field(default_factory=list)
    items: list[tuple[str, str]] = field(default_factory=list)
    """`(kind.id, uuid)` of every item that got a `uuid`, in project order."""


def new_uuid() -> str:
    """A fresh `uuid`: version 4, canonical form."""
    return str(uuid_module.uuid4())


def missing(project: Project) -> list[Missing]:
    """Every record and core document without `uuid`, by kind, the core first."""
    return [
        Missing(kind, part, record)
        for kind, section in sorted(project.sections.items())
        for part, record in section.documents()
        if record.uuid is None
    ]


def _names(items: Sequence[str]) -> str:
    shown = ", ".join(items[:SHOWN])
    rest = len(items) - SHOWN
    return f"{shown} and {rest} more" if rest > 0 else shown


def missing_message(items: Sequence[Missing], *, command: str) -> str:
    """Why `command` (`build --check`, say) refuses data with items lacking `uuid`, with the
    commands that fill them in (0.1.0:D0060)."""
    labels = [item.label for item in items]
    return (
        f"{len(labels)} item(s) have no uuid: {_names(labels)}. Every record needs one, and "
        f"{command} expects complete data, so it writes nothing; {FILL_COMMANDS}"
    )


def lock_problems(project: Project, lock: Lock | None) -> list[str]:
    """Where the data breaks the identity the lock recorded (0.1.0:D0058): an ID the lock
    knows whose item carries another `uuid`, or none. Without a lock, nothing."""
    if lock is None:
        return []
    problems: list[str] = []
    for entry in sorted(lock.documents.values(), key=lambda e: e.id):
        if entry.uuid is None or entry.id not in project.records:
            continue
        kind, record = project.records[entry.id]
        where = f"{kind}.{entry.id}"
        if record.uuid is None:
            problems.append(
                f"- {where} has no uuid, but the lock knows it as {entry.uuid}. Restore "
                f"`uuid: {entry.uuid}`; a uuid is never removed"
            )
        elif record.uuid != entry.uuid:
            problems.append(
                f"- {where} has uuid {record.uuid}, but the lock knows it as {entry.uuid}. "
                f"A uuid never changes: restore {entry.uuid}, or give the new item an ID "
                "of its own"
            )
    return problems


def check_lock(project: Project, lock: Lock | None) -> None:
    """Exit 2 when the data breaks the identity the lock recorded (`lock_problems`)."""
    problems = lock_problems(project, lock)
    if problems:
        raise InputError("\n".join(["Record identity changed:", *problems]))


def fill(project: Project, staged: Sequence[DataEdit] = ()) -> Filled:
    """Give every item without `uuid` a new one, written into its data file through its
    model's `model_save` (0.1.0:S0012). `project` was loaded with `staged` overlaid, data-file
    edits not written yet; the result's edits include them, one per file, and its project is
    loaded on the result's edits."""
    found = missing(project)
    if not found:
        return Filled(project, list(staged))
    updated = [
        (item.kind, item.part, item.record.model_copy(update={"uuid": new_uuid()}))
        for item in found
    ]
    base = {edit.path: edit.after for edit in staged}
    edits = _merged(staged, write_records(project, updated, base))
    reloaded = project.reload({edit.path: edit.after.decode("utf-8") for edit in edits})
    items = [(f"{kind}.{record.id}", str(record.uuid)) for kind, _, record in updated]
    return Filled(reloaded, edits, items)


def _merged(staged: Sequence[DataEdit], new: Sequence[DataEdit]) -> list[DataEdit]:
    """`staged` with the files `new` edits again replaced by their newer bytes, then the
    files only `new` edits."""
    newer: Mapping[Path, DataEdit] = {edit.path: edit for edit in new}
    result = [
        (
            DataEdit(
                edit.path,
                edit.rel,
                edit.before,
                newer[edit.path].after,
                edit.reformatted or newer[edit.path].reformatted,
            )
            if edit.path in newer
            else edit
        )
        for edit in staged
    ]
    known = {edit.path for edit in staged}
    return result + [edit for edit in new if edit.path not in known]


__all__ = [
    "Filled",
    "Missing",
    "check_lock",
    "fill",
    "lock_problems",
    "missing",
    "missing_message",
    "new_uuid",
]
