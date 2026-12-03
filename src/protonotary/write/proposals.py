"""Proposals: change sets staged in the state tree for review (0.1.0:S0012, "Proposals").

A proposal is `proposals/<id>/change-set.json` with the staged files beside it, below
`files/` at their project paths. Its ID has the transaction ID format. Staging takes no write
lock: the staged files go into the proposal's own folder first, and `change-set.json`, created
exclusively and last, makes the proposal exist. A folder without it is a staging that did not
finish; it is never listed, and discarding its ID removes it.

A proposal is `ready` while every operation's base still holds and `stale` once one does not;
`apply` refuses a stale proposal (exit 7), it never merges. Applying removes the proposal after
the transaction's `commit` (`Pipeline.apply`).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from .. import __version__
from ..canonical import digest
from ..errors import ConfigError, WriteBlocked, WriteFailed
from ..paths import confine
from .journal import timestamp
from .pipeline import (
    PROPOSALS_FOLDER,
    ChangeSet,
    Pipeline,
    proposal_folder,
    transaction_id,
)

CHANGE_SET_NAME = "change-set.json"

CHANGE_SET_VERSION = 1
"""Format version of `change-set.json`, its `v` field."""

STAGED_FOLDER = "files"
"""Below a proposal's folder: the staged bytes, at their project paths."""

ID_PATTERN = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{6}")
"""A proposal ID: the transaction ID format, `<UTC yyyymmddThhmmssZ>-<6 hex>`."""

ProposalState = Literal["ready", "stale"]


@dataclass(frozen=True)
class StagedOperation:
    """One operation of a proposal, as `change-set.json` holds it."""

    op: Literal["write", "delete"]
    path: str
    """The target, relative to the project root, POSIX."""
    base: str | None
    """The target's digest when staged; `None` when it did not exist."""
    after: str | None
    """The target's digest once applied; `None` after a delete."""
    staged: str | None
    """The staged file, relative to the proposal's folder; `None` for a delete."""


@dataclass(frozen=True)
class Proposal:
    """A pending proposal, read from its `change-set.json`."""

    id: str
    created: str
    source: str
    command: str
    summary: str
    version: str
    operations: tuple[StagedOperation, ...]

    def to_json(self) -> dict[str, Any]:
        return {
            "v": CHANGE_SET_VERSION,
            "id": self.id,
            "created": self.created,
            "source": self.source,
            "command": self.command,
            "summary": self.summary,
            "version": self.version,
            "operations": [
                {
                    "op": o.op,
                    "path": o.path,
                    "base": o.base,
                    "after": o.after,
                    "staged": o.staged,
                }
                for o in self.operations
            ],
        }


class Proposals:
    """The proposals of one project's state tree, through its pipeline's store."""

    def __init__(self, pipeline: Pipeline) -> None:
        self.pipeline = pipeline
        self.store = pipeline.store

    @property
    def folder(self) -> Path:
        return self.pipeline.state / PROPOSALS_FOLDER

    def _folder(self, proposal: str) -> Path:
        if not ID_PATTERN.fullmatch(proposal):
            raise ConfigError(f"not a proposal ID: {proposal!r}{self._pending_text()}")
        return proposal_folder(self.pipeline.state, proposal)

    # Staging

    def stage(
        self, changes: ChangeSet, *, source: str, command: str, summary: str
    ) -> Proposal | None:
        """Stage `changes` as a new proposal; `None` when there is nothing to change. Exit 7
        while a journal is incomplete, exit 1 for a target out of scope, exit 6 when the
        state tree cannot be written (nothing is left behind then)."""
        self.pipeline.refuse_if_incomplete()
        if not changes:
            return None
        changes = self.pipeline.confined(changes)
        proposal_id = transaction_id()
        folder = self._folder(proposal_id)
        operations = []
        root = self.pipeline.root
        try:
            self.pipeline.ensure_tree(proposal_id)
            for operation in changes:
                rel = operation.path.relative_to(root).as_posix()
                staged = None
                if operation.op == "write":
                    assert operation.data is not None
                    staged = f"{STAGED_FOLDER}/{rel}"
                    self.store.write(folder / staged, operation.data, proposal_id)
                operations.append(
                    StagedOperation(
                        operation.op, rel, operation.base, operation.after, staged
                    )
                )
            proposal = Proposal(
                id=proposal_id,
                created=timestamp(),
                source=source,
                command=command,
                summary=summary,
                version=__version__,
                operations=tuple(operations),
            )
            data = json.dumps(proposal.to_json(), indent=2, ensure_ascii=False) + "\n"
            self.store.create(folder / CHANGE_SET_NAME, data.encode("utf-8"))
        except OSError as exc:
            try:
                if self.store.names(folder):
                    self.store.remove_tree(folder)
            except OSError:
                pass
            raise WriteFailed(
                f"{command}: could not stage the proposal in "
                f"{self.pipeline.rel(self.folder)}: {exc}; nothing was staged"
            ) from exc
        return proposal

    # Reading

    def ids(self) -> list[str]:
        """IDs of the pending proposals, oldest first; unfinished stagings are left out."""
        return [
            name
            for name in self.store.names(self.folder)
            if ID_PATTERN.fullmatch(name)
            and self.store.read(self.folder / name / CHANGE_SET_NAME) is not None
        ]

    def _pending_text(self) -> str:
        try:
            ids = self.ids()
        except OSError:
            return ""
        return f"; pending: {', '.join(ids)}" if ids else "; no proposal is pending"

    def load(self, proposal: str) -> Proposal:
        """The proposal `proposal`; exit 1 when it is unknown or its change set is damaged,
        exit 6 when it cannot be read."""
        folder = self._folder(proposal)
        try:
            data = self.store.read(folder / CHANGE_SET_NAME)
        except OSError as exc:
            raise WriteFailed(f"could not read proposal {proposal}: {exc}") from exc
        if data is None:
            raise ConfigError(f"unknown proposal {proposal}{self._pending_text()}")
        try:
            raw = json.loads(data)
            operations = tuple(
                StagedOperation(
                    op=o["op"],
                    path=o["path"],
                    base=o["base"],
                    after=o["after"],
                    staged=o["staged"],
                )
                for o in raw["operations"]
            )
            loaded = Proposal(
                id=raw["id"],
                created=raw["created"],
                source=raw["source"],
                command=raw["command"],
                summary=raw["summary"],
                version=raw["version"],
                operations=operations,
            )
            valid = (
                raw.get("v") == CHANGE_SET_VERSION
                and loaded.id == proposal
                and all(o.op in ("write", "delete") for o in operations)
                and all(isinstance(o.path, str) for o in operations)
                and all((o.staged is None) == (o.op == "delete") for o in operations)
            )
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise ConfigError(
                f"proposal {proposal}: {self.pipeline.rel(folder / CHANGE_SET_NAME)} is "
                f"damaged. Discard it with `protonotary proposals --discard {proposal}`"
            )
        return loaded

    def target(self, operation: StagedOperation) -> Path:
        """An operation's target in the project; exit 1 when it leaves the root or lies in
        the state tree, as an edited change set could name it."""
        return confine(
            self.pipeline.root,
            PurePosixPath(operation.path),
            setting="proposal target",
            avoid=self.pipeline.state,
        )

    def current(self, operation: StagedOperation) -> bytes | None:
        """The target's bytes now."""
        return self.store.read(self.target(operation))

    def staged_bytes(self, proposal: Proposal, operation: StagedOperation) -> bytes:
        """The bytes an operation writes; exit 1 when they are missing or do not match the
        change set's `after` digest."""
        assert operation.staged is not None
        folder = self._folder(proposal.id)
        path = confine(folder, PurePosixPath(operation.staged), setting="staged file")
        data = self.store.read(path)
        if data is None or digest(data) != operation.after:
            raise ConfigError(
                f"proposal {proposal.id}: the staged {operation.path} is missing or "
                f"damaged. Discard it with `protonotary proposals --discard {proposal.id}`"
            )
        return data

    def moved(self, proposal: Proposal) -> list[str]:
        """The targets whose bytes no longer have their base: what makes it stale."""
        return [
            o.path
            for o in proposal.operations
            if _digest_or_none(self.current(o)) != o.base
        ]

    def state(self, proposal: Proposal) -> ProposalState:
        return "stale" if self.moved(proposal) else "ready"

    # Applying and discarding

    def change_set(self, proposal: Proposal) -> ChangeSet:
        """The proposal's operations with their staged bytes, ready for `Pipeline.apply`;
        exit 7 naming the files when it is stale, exit 6 when it cannot be read."""
        try:
            return self._change_set(proposal)
        except OSError as exc:
            raise WriteFailed(
                f"could not read proposal {proposal.id} or the files it changes: {exc}; "
                "nothing was written"
            ) from exc

    def _change_set(self, proposal: Proposal) -> ChangeSet:
        moved = self.moved(proposal)
        if moved:
            raise WriteBlocked(
                f"proposal {proposal.id} is stale: {', '.join(moved)} changed since it was "
                "staged; nothing was written. Propose the change again and discard this one "
                f"(`protonotary proposals --discard {proposal.id}`)"
            )
        changes = ChangeSet()
        for operation in proposal.operations:
            target = self.target(operation)
            if operation.op == "write":
                changes.write(
                    target, self.staged_bytes(proposal, operation), operation.base
                )
            else:
                changes.delete(target, operation.base)
        return changes

    def apply(self, proposal: Proposal, *, command: str) -> str:
        """Apply a ready proposal as one transaction and remove it; returns the transaction's
        ID. Exit 7 when it is stale or another write blocks it."""
        changes = self.change_set(proposal)
        return self.apply_changes(proposal, changes, command=command)

    def apply_changes(
        self, proposal: Proposal, changes: ChangeSet, *, command: str
    ) -> str:
        """Apply `changes`, the proposal's `change_set`, and remove the proposal."""
        tx = self.pipeline.apply(changes, command=command, proposal=proposal.id)
        assert tx is not None  # a proposal is never empty
        return tx

    def exists(self, proposal: str) -> bool:
        """Whether a folder of that ID exists, finished or not."""
        return bool(self.store.names(self._folder(proposal)))

    def discard(self, proposal: str) -> None:
        """Remove the proposal's folder; exit 1 when there is none."""
        folder = self._folder(proposal)
        if not self.store.names(folder):
            raise ConfigError(f"unknown proposal {proposal}{self._pending_text()}")
        try:
            self.store.remove_tree(folder)
        except OSError as exc:
            raise WriteFailed(
                f"could not discard proposal {proposal}: {exc}; remove "
                f"{self.pipeline.rel(folder)} by hand"
            ) from exc


def _digest_or_none(data: bytes | None) -> str | None:
    return digest(data) if data is not None else None
