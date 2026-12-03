"""The write pipeline: state tree, write lock and journalled apply (0.1.0:S0012, 0.1.0:D0046).

Every file protonotary writes into the project goes through `Pipeline.apply` (0.1.0:D0023). It
confines every target below the project root and outside the state tree, takes the write
lock, refuses while an earlier transaction is incomplete or a target changed since it was
planned (exit 7), journals `begin`, then for each operation in the change set's order backs up
the current file, checks the backup against the planned base, journals `backup`, changes the
file atomically and journals `done`; then `commit` and `end`, and releases the lock. A failure,
or a file changed while the transaction runs, rolls the transaction back at once from its
backups; `recover` (in `recover.py`) settles one a crash left behind.

The pipeline's state lives on a `Pipeline` object per project, never in module globals.
"""

import dataclasses
import json
import os
import secrets
import socket
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from .. import __version__
from ..canonical import digest
from ..errors import ConfigError, ProtonotaryError, WriteBlocked, WriteFailed
from ..paths import confine, relative
from .journal import (
    JOURNAL_NAME,
    STATE_TEXT,
    Journal,
    JournalReading,
    State,
    parse_journal,
    timestamp,
)
from .store import DiskStore, Store, temporary_path

GITIGNORE = b"*\n"
"""The state tree's own `.gitignore`: it ignores itself, the user's `.gitignore` stays."""

LOCK_NAME = "write.lock"

TX_FOLDER = "tx"

PROPOSALS_FOLDER = "proposals"
"""Below the state tree: one folder per pending proposal (0.1.0:S0012, "Proposals")."""

BACKUP_FOLDER = "backup"
"""Below a transaction's folder: the bytes it replaced or deleted, at their project paths."""

BESIDE_SUFFIX = ".protonotary-backup"
"""Appended to a file's name for the backup that a roll-back leaves beside a file changed since
the transaction wrote it (0.1.0:S0012, "Recover"). When that name holds other bytes already,
the transaction ID goes before the suffix, so an earlier one is never overwritten."""

KEEP_TRANSACTIONS = 3
"""Closed transactions kept in the state tree with their backups, the newest first (pipeline
Q6)."""


def transaction_id() -> str:
    """`<UTC yyyymmddThhmmssZ>-<6 hex>`."""
    return f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(3)}"


@dataclass(frozen=True)
class Operation:
    """One step of a change set: write `data` to `path`, or delete `path`. `base` is the
    digest of the file when the change was planned, `None` when it did not exist."""

    op: Literal["write", "delete"]
    path: Path
    base: str | None
    data: bytes | None = None

    @property
    def after(self) -> str | None:
        """The file's digest once the operation is done; `None` after a delete."""
        return digest(self.data) if self.data is not None else None


@dataclass
class ChangeSet:
    """The ordered operations of one write; they are applied in the order added. One path
    takes one operation: a second is a planning error, refused before anything is written,
    since its backup and roll-back would see the first operation's result as the file's
    original."""

    operations: list[Operation] = field(default_factory=list)
    _targets: set[Path] = field(default_factory=set, repr=False)

    def write(self, path: Path, data: bytes, base: str | None) -> None:
        self._add(Operation("write", path, base, data))

    def delete(self, path: Path, base: str | None) -> None:
        self._add(Operation("delete", path, base))

    def _add(self, operation: Operation) -> None:
        target = operation.path.resolve()
        if target in self._targets:
            raise ValueError(f"two operations on {operation.path} in one change set")
        self._targets.add(target)
        self.operations.append(operation)

    def __iter__(self) -> Iterator[Operation]:
        return iter(self.operations)

    def __len__(self) -> int:
        return len(self.operations)


@dataclass
class Incomplete:
    """A transaction whose journal is not closed."""

    tx: str
    state: State
    reading: JournalReading

    @property
    def started(self) -> str:
        """When it began, from the `begin` line; empty when the journal has none."""
        return str((self.reading.begin or {}).get("ts", ""))


Undo = Literal["restored", "removed", "kept"]
"""What undoing one operation does: put the backup back, remove a file the transaction
created, or keep a file changed since the transaction wrote it."""


@dataclass(frozen=True)
class UndoStep:
    """One operation of a transaction to undo, newest first."""

    action: Undo
    entry: dict[str, Any]
    """The operation's journal fields: `op`, `path`, `before`, `after`."""

    beside: str | None = None
    """Where a kept file's backup goes; `None` when the transaction created the file or no
    sound backup exists."""

    unknown: bool = False
    """Kept because no readable journal line says what the transaction did to the file: its
    `backup` line is damaged (pipeline P1)."""

    @property
    def path(self) -> str:
        return str(self.entry["path"])


class ChangedMeanwhile(Exception):
    """A target changed after the bases were checked, while the transaction ran."""

    def __init__(self, path: str) -> None:
        super().__init__(path)
        self.path = path


class Pipeline:
    """Applies change sets to one project root, with its state tree in `state`."""

    def __init__(self, root: Path, state: Path, store: Store | None = None) -> None:
        self.root = root.resolve()
        self.state = state
        self.store: Store = store or DiskStore()
        self._lock_data: bytes | None = None
        """The bytes of the write lock this pipeline holds, so it never removes another's."""

    @property
    def lock_path(self) -> Path:
        return self.state / LOCK_NAME

    @property
    def tx_folder(self) -> Path:
        return self.state / TX_FOLDER

    def rel(self, path: Path) -> str:
        """`path` relative to the root; resolving only when the plain path is not below it,
        since resolving every path costs seconds on slow mounts."""
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return relative(self.root, path)

    # Reading the state

    def incomplete(self) -> list[Incomplete]:
        """Transactions with an incomplete journal, oldest first by their `begin` time (IDs
        from the same second do not sort by time)."""
        found = []
        for name in self.store.names(self.tx_folder):
            reading = self.reading(name)
            if reading.state != "closed":
                found.append(Incomplete(tx=name, state=reading.state, reading=reading))
        return sorted(found, key=lambda item: (item.started, item.tx))

    def reading(self, tx: str) -> JournalReading:
        """What the journal of transaction `tx` says."""
        return parse_journal(self.store.read(self.tx_folder / tx / JOURNAL_NAME))

    def holder(self, data: bytes | None = None) -> dict[str, Any] | None:
        """What the write lock says about its holder, or the lock bytes `data` say; `None`
        when no lock is held, `{}` when the lock cannot be read."""
        if data is None:
            data = self.store.read(self.lock_path)
        if data is None:
            return None
        try:
            holder = json.loads(data)
        except ValueError:
            return {}
        return holder if isinstance(holder, dict) else {}

    def refuse_if_incomplete(self, *, own_lock: bool = False) -> None:
        """Exit 7 when an earlier transaction is incomplete, naming the lock's holder when
        another writer is applying. Writing commands and `build --check` call it before they
        plan, `apply` again under its own lock (0.1.0:S0012)."""
        incomplete = self.incomplete()
        if not incomplete:
            return
        holder = None if own_lock else self.holder()
        if holder is not None:
            raise WriteBlocked(self._held_message(holder))
        names = ", ".join(
            f"{item.tx} is {STATE_TEXT[item.state]}" for item in incomplete
        )
        raise WriteBlocked(
            f"an earlier write was interrupted: transaction {names} "
            f"(journal in {self.rel(self.tx_folder)}); nothing was written. "
            "Run `protonotary recover` to settle it"
        )

    def held_text(self, holder: dict[str, Any]) -> str:
        """ "the write lock … is held by …", naming what the lock says of its holder."""
        who = (
            f"pid {holder.get('pid', '?')} on {holder.get('host', '?')} "
            f"({holder.get('command', '?')}, transaction {holder.get('tx') or '-'}, "
            f"since {holder.get('started', '?')})"
            if holder
            else "a process that left it unreadable"
        )
        return f"the write lock {self.rel(self.lock_path)} is held by {who}"

    def _held_message(self, holder: dict[str, Any]) -> str:
        return (
            f"{self.held_text(holder)}; nothing was written. Retry when it is done; if that "
            "process is gone, run `protonotary recover`"
        )

    # Applying

    def ensure_tree(self, tag: str) -> None:
        """Create the state tree with its self-ignoring `.gitignore`; `tag` names the
        temporary file, so two first writers never share one."""
        gitignore = self.state / ".gitignore"
        if self.store.read(gitignore) is None:
            self.store.write(gitignore, GITIGNORE, tag)

    def apply(
        self, changes: ChangeSet, *, command: str, proposal: str | None = None
    ) -> str | None:
        """Apply `changes` as one journalled transaction; returns its ID, `None` when there was
        nothing to apply. Exit 7 before a byte is written when the lock is held, a journal is
        incomplete or a target changed since planned; exit 6 on an I/O failure, after rolling
        the transaction back (naming `recover` when that fails too). `proposal` names the
        proposal the change set comes from: its `begin` line carries it, and the proposal is
        removed after `commit`, with the clean-up."""
        if not changes:
            # With nothing to write, a held lock alone does not block (0.1.0:S0012); an
            # incomplete journal still does, as for every writing command.
            self.refuse_if_incomplete()
            return None
        changes = self.confined(changes)
        tx = transaction_id()
        try:
            self.ensure_tree(tx)
            self._acquire(tx, command)
        except OSError as exc:
            raise WriteFailed(
                f"{command}: could not take the write lock in {self.rel(self.state)}: {exc}; "
                "nothing was written"
            ) from exc
        try:
            try:
                self.refuse_if_incomplete(own_lock=True)
                self._check_bases(changes)
            except OSError as exc:
                raise WriteFailed(
                    f"{command}: could not check the project before writing: {exc}; "
                    "nothing was written"
                ) from exc
            self._run(tx, changes, command, proposal)
        except BaseException:
            self._release(quiet=True)
            raise
        self._release()
        return tx

    def take_lock(self, command: str) -> None:
        """Take the write lock outside a transaction, as `recover` does while it settles;
        exit 7 when it is held, exit 6 when it cannot be created."""
        try:
            self._acquire(None, command)
        except OSError as exc:
            raise WriteFailed(
                f"{command}: could not take the write lock in {self.rel(self.state)}: {exc}; "
                "nothing was changed"
            ) from exc

    def release_lock(self) -> None:
        """Remove the write lock taken with `take_lock`."""
        self._release(done="recovery is done")

    def confined(self, changes: ChangeSet) -> ChangeSet:
        """`changes` with each target resolved (`paths.confine`); exit 1 for a target
        outside the project root, inside the state tree or the root itself, before anything
        is locked or written."""
        confined = ChangeSet()
        for operation in changes:
            target = confine(
                self.root,
                operation.path,
                setting="write target",
                absolute=True,
                avoid=self.state,
            )
            if target == self.root:
                raise ConfigError(f"write target {operation.path}: not a file path")
            confined.operations.append(dataclasses.replace(operation, path=target))
        return confined

    def _acquire(self, tx: str | None, command: str) -> None:
        holder = {
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "command": command,
            "tx": tx,
            "started": timestamp(),
        }
        data = (json.dumps(holder, separators=(",", ":")) + "\n").encode("utf-8")
        try:
            self.store.create(self.lock_path, data)
        except FileExistsError:
            raise WriteBlocked(self._held_message(self.holder() or {})) from None
        self._lock_data = data

    def _release(
        self, *, quiet: bool = False, done: str = "the change was written"
    ) -> None:
        """Remove the write lock if it is still the one this pipeline took (`recover
        --break-lock` may have removed it, and another writer taken it since); `quiet` while
        another error is on its way out; `done` says what happened before, in the error.
        """
        ours, self._lock_data = self._lock_data, None
        try:
            if ours is not None and self.store.read(self.lock_path) == ours:
                self.store.delete(self.lock_path)
        except OSError as exc:
            if quiet:
                return
            raise WriteFailed(
                f"the write lock {self.rel(self.lock_path)} could not be removed: {exc}; "
                f"{done}. Run `protonotary recover` to remove the lock"
            ) from exc

    def _check_bases(self, changes: ChangeSet) -> None:
        moved = [
            self.rel(operation.path)
            for operation in changes
            if _digest_or_none(self.store.read(operation.path)) != operation.base
        ]
        if moved:
            raise WriteBlocked(
                f"changed since the write was planned: {', '.join(moved)}; nothing was "
                "written. Run the command again"
            )

    def _run(
        self, tx: str, changes: ChangeSet, command: str, proposal: str | None
    ) -> None:
        journal = Journal(self.store, self.tx_folder / tx, tx)
        entries = [self._entry(operation) for operation in changes]
        current = None
        stage = "start"
        who: dict[str, Any] = {"proposal": proposal} if proposal is not None else {}
        try:
            journal.begin(
                entries,
                command=command,
                pid=os.getpid(),
                host=socket.gethostname(),
                version=__version__,
                **who,
            )
            stage = "change"
            for operation, entry in zip(changes, entries, strict=True):
                current = entry["path"]
                self._change(tx, journal, operation, entry)
            current = None
            journal.event("commit")
            stage = "clean"
            self._clean_up(tx, proposal)
            journal.event("end")
        except Exception as exc:  # pylint: disable=broad-exception-caught
            # any failure mid-change rolls back; only an OSError becomes exit 6 here
            if stage == "start":
                if not isinstance(exc, OSError):
                    raise
                raise WriteFailed(
                    f"{command}: could not start the journal of transaction {tx}: {exc}; "
                    "nothing was written"
                ) from exc
            if stage == "clean":
                if not isinstance(exc, OSError):
                    raise
                raise WriteFailed(
                    f"{command}: the change was written, but cleaning up transaction {tx} "
                    f"failed: {exc}; further writes are blocked. Run `protonotary recover`"
                ) from exc
            if isinstance(exc, ChangedMeanwhile):
                failure = f"{command}: changed since the write was planned: {exc.path}"
            else:
                where = f" writing {current}" if current is not None else ""
                failure = f"{command} failed{where}: {exc}"
            self._fail_and_roll_back(tx, failure, exc)

    def _change(
        self, tx: str, journal: Journal, operation: Operation, entry: dict[str, Any]
    ) -> None:
        """Back up the target, check the backup against the planned base, journal `backup`,
        change it, journal `done`. A write keeps the backup as a hard link (else a copy) and
        replaces the target atomically; a delete renames the target into the backup, so its
        `backup` line comes first. A file edited since the bases were checked raises
        `ChangedMeanwhile` before it is changed, so the edit is never overwritten."""
        backup = self.backup_path(tx, entry["path"])
        if operation.op == "write":
            assert operation.data is not None
            if operation.base is not None:
                try:
                    self.store.link(operation.path, backup)
                except FileNotFoundError:
                    raise ChangedMeanwhile(entry["path"]) from None
            self._check_backup(operation, backup, entry["path"])
            journal.event("backup", **entry)
            self.store.write(operation.path, operation.data, tx)
        else:
            if operation.base is None:
                self._check_backup(operation, backup, entry["path"])
            journal.event("backup", **entry)
            if operation.base is not None:
                try:
                    self.store.move(operation.path, backup)
                    self._check_backup(operation, backup, entry["path"])
                except (ChangedMeanwhile, FileNotFoundError):
                    # put the edited file back; `restored` takes it out of the roll-back
                    if self.store.read(operation.path) is None:
                        if self.store.read(backup) is not None:
                            self.store.move(backup, operation.path)
                    journal.event("restored", **entry)
                    raise ChangedMeanwhile(entry["path"]) from None
        journal.event("done", **entry)

    def _check_backup(self, operation: Operation, backup: Path, rel: str) -> None:
        """Raise `ChangedMeanwhile` unless the backup just taken holds the planned base; for
        an operation planned on a missing file, unless the target is still missing."""
        if operation.base is None:
            if self.store.read(operation.path) is not None:
                raise ChangedMeanwhile(rel)
        elif _digest_or_none(self.store.read(backup)) != operation.base:
            raise ChangedMeanwhile(rel)

    def _fail_and_roll_back(self, tx: str, failure: str, exc: Exception) -> None:
        """Roll back a transaction that failed while changing files, then raise: exit 6 for
        an I/O failure, the original error otherwise."""
        try:
            steps = self.roll_back(tx)
        except (OSError, ProtonotaryError) as undo:
            raise WriteFailed(
                f"{failure}; rolling back failed too: {undo}; transaction {tx} is "
                "incomplete and further writes are blocked. Run `protonotary recover`"
            ) from exc
        kept = [step for step in steps if step.action == "kept"]
        if isinstance(exc, ChangedMeanwhile):
            again = "Run the command again"
            if kept:
                raise WriteBlocked(
                    f"{failure}; rolled back, except files changed meanwhile, which were "
                    "kept: "
                    + ", ".join(_kept_text(step) for step in kept)
                    + f". {again}"
                ) from None
            raise WriteBlocked(
                f"{failure}; rolled back, nothing changed. {again}"
            ) from None
        if not isinstance(exc, OSError):
            raise exc
        if kept:
            raise WriteFailed(
                f"{failure}; rolled back, except files changed meanwhile, which were kept: "
                + ", ".join(_kept_text(step) for step in kept)
            ) from exc
        raise WriteFailed(f"{failure}; rolled back, nothing changed") from exc

    # Rolling back

    def backup_path(self, tx: str, rel: str) -> Path:
        """Where transaction `tx` keeps the backup of project file `rel`, which a journal
        line names: below the transaction's backup folder, never outside it."""
        clean = self.target(rel).relative_to(self.root)
        backup = Path(TX_FOLDER, tx, BACKUP_FOLDER, clean)
        return confine(self.state, backup, setting="backup", scope="the state tree")

    def target(self, rel: str) -> Path:
        """The project file a journal line names; one outside the root or inside the state
        tree is refused, as a damaged or edited journal could name it."""
        return confine(self.root, rel, setting="journal path", avoid=self.state)

    def undo_plan(self, tx: str, reading: JournalReading) -> list[UndoStep]:
        """What rolling back `tx` does, newest operation first. Every operation with a
        `backup` line counts, done or not: one interrupted mid-change is settled by the
        target's digest. A target with its `before` digest needs nothing (never changed, or
        restored by an earlier attempt), nor does one with a `restored` line; one with its
        `after` digest is restored, any other is kept. With damaged journal lines, an
        operation of `begin` that has no readable `backup` line and whose target changed is
        kept as `unknown`: the journal cannot say what happened to it."""
        steps = []
        restored = reading.restored
        backed_up = {entry["path"] for entry in reading.backups}
        for entry in reversed(reading.backups):
            if entry["path"] in restored:
                continue
            current = _digest_or_none(self.store.read(self.target(entry["path"])))
            before, after = entry.get("before"), entry.get("after")
            if current == before:
                continue
            if current == after:
                action: Undo = "removed" if before is None else "restored"
                steps.append(UndoStep(action, entry))
            else:
                beside = self._beside(tx, entry) if before is not None else None
                steps.append(UndoStep("kept", entry, beside=beside))
        if not reading.damaged:
            return steps
        for entry in reversed(self.planned(reading)):
            if entry["path"] in backed_up or entry["path"] in restored:
                continue
            current = _digest_or_none(self.store.read(self.target(entry["path"])))
            if current == entry.get("before"):
                continue
            sound = entry.get("before") is not None and _digest_or_none(
                self.store.read(self.backup_path(tx, entry["path"]))
            ) == entry.get("before")
            beside = self._beside(tx, entry) if sound else None
            steps.append(UndoStep("kept", entry, beside=beside, unknown=True))
        return steps

    @staticmethod
    def planned(reading: JournalReading) -> list[dict[str, Any]]:
        """The operations the `begin` line names, as `op`, `path`, `before`, `after`."""
        return [
            {key: entry.get(key) for key in ("op", "path", "before", "after")}
            for entry in (reading.begin or {}).get("ops", [])
            if isinstance(entry, dict) and isinstance(entry.get("path"), str)
        ]

    def damage(
        self, tx: str, reading: JournalReading, steps: list[UndoStep]
    ) -> str | None:
        """Why `recover` cannot settle `tx` on its own, or `None`: damaged journal lines
        while the `begin` line is lost or a file's state is unknown (pipeline P1)."""
        if not reading.damaged:
            return None
        unknown = [step for step in steps if step.unknown]
        if reading.begin is not None and not unknown:
            return None
        lines = ", ".join(str(number) for number in reading.damaged)
        folder = self.rel(self.tx_folder / tx)
        if reading.begin is None:
            what = (
                "its `begin` line is lost, so the files it changed are unknown; compare "
                f"the project with the backups in {folder}/{BACKUP_FOLDER}"
            )
        else:
            what = "check these files by hand: " + ", ".join(
                _kept_text(step) for step in unknown
            )
        # Pipeline P1 (decided 2026-11-27): recover puts back what the readable lines name,
        # keeps the rest, names it and leaves the journal for a person.
        return (
            f"line {lines} of its journal is damaged, so it cannot be rolled back on its "
            f"own; {what}. Then remove {folder} to unblock writes"
        )

    def _beside(self, tx: str, entry: dict[str, Any]) -> str:
        """Where a kept file's earlier content goes: `<name>.protonotary-backup`, unless that
        holds other bytes already, then `<name>.<tx>.protonotary-backup`."""
        plain = str(entry["path"]) + BESIDE_SUFFIX
        current = self.store.read(self.target(plain))
        if current is None or digest(current) == entry.get("before"):
            return plain
        return f"{entry['path']}.{tx}{BESIDE_SUFFIX}"

    def roll_back(self, tx: str) -> list[UndoStep]:
        """Undo transaction `tx` from its backups and close its journal (`rollback`, a
        `restored` line per file put back, `end`); returns the steps taken. A kept file gets
        its backup beside it. Raises `OSError` or `ProtonotaryError` when a step fails, or
        after undoing what it can of a journal with damaged lines; the journal then stays
        incomplete. Undoing again after an interruption is safe."""
        reading = self.reading(tx)
        steps = self.undo_plan(tx, reading)
        damage = self.damage(tx, reading, steps)
        journal = Journal(
            self.store, self.tx_folder / tx, tx, seq=reading.next_seq, torn=reading.torn
        )
        journal.event("rollback")
        for step in steps:
            target = self.target(step.path)
            if step.action == "removed":
                self.store.delete(target)
            elif step.action == "restored":
                self.store.write(target, self._backup_bytes(tx, step), tx)
            elif step.beside is not None:
                self.store.write(
                    self.target(step.beside), self._backup_bytes(tx, step), tx
                )
            if step.action != "kept":
                journal.event("restored", **step.entry)
        for entry in (reading.begin or {}).get("ops", []):
            if isinstance(entry, dict) and "path" in entry:
                # a temporary file a crash left mid-write
                self.store.delete(temporary_path(self.target(entry["path"]), tx))
        if damage is not None:
            raise WriteFailed(damage)
        # Keeping a changed file closes the journal (0.1.0:S0012), so the next
        # `recover` and `build` are not blocked by it.
        journal.event("end")
        return steps

    def finish(self, tx: str) -> None:
        """Finish the clean-up of a committed transaction: remove the proposal it applied,
        prune, then `end`."""
        reading = self.reading(tx)
        proposal = (reading.begin or {}).get("proposal")
        self._clean_up(tx, proposal if isinstance(proposal, str) else None)
        Journal(
            self.store, self.tx_folder / tx, tx, seq=reading.next_seq, torn=reading.torn
        ).event("end")

    def _backup_bytes(self, tx: str, step: UndoStep) -> bytes:
        data = self.store.read(self.backup_path(tx, step.path))
        if data is None or digest(data) != step.entry.get("before"):
            raise WriteFailed(
                f"the backup of {step.path} in transaction {tx} is missing or damaged"
            )
        return data

    def _entry(self, operation: Operation) -> dict[str, Any]:
        # `confined` resolved each path below the root, so backups stay in the transaction
        # folder and the plain `relative_to` holds.
        return {
            "op": operation.op,
            "path": operation.path.relative_to(self.root).as_posix(),
            "before": operation.base,
            "after": operation.after,
        }

    def _clean_up(self, tx: str, proposal: str | None) -> None:
        """After `commit`: remove the applied proposal, then old transactions."""
        if proposal is not None:
            folder = proposal_folder(self.state, proposal)
            if self.store.names(folder):
                self.store.remove_tree(folder)
        self._prune(keep=tx)

    def _prune(self, keep: str) -> None:
        """Remove closed transactions beyond the newest `KEEP_TRANSACTIONS`; `keep` is the
        running one, which always stays."""
        closed = []
        for name in self.store.names(self.tx_folder):
            if name == keep:
                continue
            reading = parse_journal(
                self.store.read(self.tx_folder / name / JOURNAL_NAME)
            )
            if reading.state == "closed":
                begin = reading.begin or {}
                closed.append((str(begin.get("ts", "")), name))
        others = KEEP_TRANSACTIONS - 1
        for _, name in sorted(closed, reverse=True)[others:]:
            self.store.remove_tree(self.tx_folder / name)


def proposal_folder(state: Path, proposal: str) -> Path:
    """The folder of a proposal below the state tree's proposals folder, never outside."""
    return confine(
        state,
        Path(PROPOSALS_FOLDER, proposal),
        setting="proposal",
        scope="the state tree",
    )


def _digest_or_none(data: bytes | None) -> str | None:
    return digest(data) if data is not None else None


def _kept_text(step: UndoStep) -> str:
    if step.beside is not None:
        return f"{step.path} (its earlier content in {step.beside})"
    if step.entry.get("before") is None:
        return f"{step.path} (created by the transaction)"
    return f"{step.path} (no sound backup of its earlier content)"
