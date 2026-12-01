"""`recover`: settle transactions a crash left incomplete (0.1.0:S0012, "Recover").

An open or rolling-back transaction is rolled back from its backups, never rolled forward;
`build` redoes the work. A committed one only has its clean-up finished. A write lock left
behind is removed when its process is gone; one from another host, or naming a process that
still runs, needs `--break-lock`.
"""

import ctypes
import os
import socket
from dataclasses import dataclass, field
from typing import Any, Literal

from ..errors import ProtonotaryError, WriteBlocked
from ..paths import relative
from .journal import STATE_TEXT, State
from .pipeline import Incomplete, Pipeline, UndoStep

LockVerdict = Literal["stale", "live", "foreign"]

FRESH_LOCK_SECONDS = 5.0
"""An unreadable write lock younger than this may be one a writer is creating right now."""


@dataclass
class Settlement:
    """What recovery does, or did, with one incomplete transaction."""

    tx: str
    state: State
    steps: list[UndoStep] = field(default_factory=list)
    """For an open or rolling-back transaction: the files to put back, newest first."""

    failed: str | None = None
    """Why settling it failed; its journal then stays incomplete."""

    damaged: str | None = None
    """Why its damaged journal keeps `recover` from settling it on its own (pipeline P1);
    the roll-back still puts back what the readable lines name."""

    @property
    def kept(self) -> list[UndoStep]:
        return [step for step in self.steps if step.action == "kept"]

    @property
    def rolls_back(self) -> bool:
        return self.state != "committed"

    def summary(self, *, done: bool) -> str:
        """One line for stderr about this transaction."""
        state = STATE_TEXT[self.state]
        if not self.rolls_back:
            verb = "finished" if done else "would finish"
            return f"transaction {self.tx} is {state}: {verb} its clean-up"
        verb = "rolled back" if done else "would roll back"
        changed = len([s for s in self.steps if s.action != "kept"])
        return (
            f"transaction {self.tx} is {state}: {verb}, {changed} file"
            f"{'' if changed == 1 else 's'} put back"
        )


@dataclass
class Recovery:
    """The outcome of `recover`, or under `check` what it would do."""

    checked: bool
    lock: str | None = None
    """The write lock removed (or to remove), described by its holder."""

    settlements: list[Settlement] = field(default_factory=list)

    @property
    def acted(self) -> bool:
        """Whether recovery changed, or would change, anything."""
        return self.lock is not None or bool(self.settlements)

    @property
    def kept(self) -> list[UndoStep]:
        return [step for item in self.settlements for step in item.kept]

    @property
    def failed(self) -> list[Settlement]:
        """Settlements that failed, or would fail, so the journal stays incomplete."""
        return [
            item
            for item in self.settlements
            if item.failed is not None or item.damaged is not None
        ]


def recover(
    pipeline: Pipeline, *, check: bool = False, break_lock: bool = False
) -> Recovery:
    """Settle every incomplete transaction of `pipeline`, newest first; with `check`, only
    report what would be done. Exit 7 (WriteBlocked) without `break_lock` when the write
    lock names a process that runs on this host, or one on another host while a journal is
    open. `break_lock` removes any lock: the user's word that its process is gone."""
    raw = pipeline.store.read(pipeline.lock_path)
    holder = pipeline.holder(raw)
    incomplete = pipeline.incomplete()
    recovery = Recovery(checked=check)
    if holder is not None:
        age = pipeline.store.age(pipeline.lock_path) if not holder else None
        verdict = lock_verdict(holder, journal_open=bool(incomplete), age=age)
        # `--break-lock` removes a lock naming a running process too (pipeline P4, decided
        # 2026-11-27): after a restart its process ID may belong to an unrelated process.
        if verdict == "live" and not break_lock:
            raise WriteBlocked(
                pipeline.held_text(holder)
                + "; that process is still running. Retry when it is done; if it is no "
                "protonotary writer (its process ID reused after a restart), run "
                "`protonotary recover --break-lock`"
            )
        if verdict == "foreign" and not break_lock:
            raise WriteBlocked(
                pipeline.held_text(holder)
                + "; whether that process still runs cannot be told from this host. If it "
                "does not, run `protonotary recover --break-lock`"
            )
        recovery.lock = pipeline.held_text(holder)
    plans = [_plan(pipeline, item) for item in reversed(incomplete)]
    recovery.settlements = plans
    if check or not recovery.acted:
        return recovery
    if holder is not None:
        # compare, then delete: never remove a lock another process took meanwhile
        if pipeline.store.read(pipeline.lock_path) not in (raw, None):
            lock = relative(pipeline.root, pipeline.lock_path)
            raise WriteBlocked(
                f"the write lock {lock} changed while recover looked at it; nothing was "
                "changed. Run `protonotary recover` again"
            )
        pipeline.store.delete(pipeline.lock_path)
    if not plans:
        return recovery
    pipeline.take_lock("recover")
    try:
        for settlement in plans:
            _settle(pipeline, settlement)
    finally:
        pipeline.release_lock()
    return recovery


def _plan(pipeline: Pipeline, item: Incomplete) -> Settlement:
    settlement = Settlement(tx=item.tx, state=item.state)
    if settlement.rolls_back:
        try:
            settlement.steps = pipeline.undo_plan(item.tx, item.reading)
            settlement.damaged = pipeline.damage(
                item.tx, item.reading, settlement.steps
            )
        except (OSError, ProtonotaryError) as exc:
            settlement.failed = str(exc)
    return settlement


def _settle(pipeline: Pipeline, settlement: Settlement) -> None:
    if settlement.failed is not None:
        return
    try:
        if settlement.rolls_back:
            settlement.steps = pipeline.roll_back(settlement.tx)
        else:
            pipeline.finish(settlement.tx)
    except (OSError, ProtonotaryError) as exc:
        settlement.failed = str(exc)


def lock_verdict(
    holder: dict[str, Any], *, journal_open: bool, age: float | None = None
) -> LockVerdict:
    """Whether a write lock may go: `stale` (its process is gone on this host, or no
    journal is open), `live` (its process runs on this host, or it is unreadable and
    younger than `FRESH_LOCK_SECONDS`, by `age`) or `foreign` (another host, or unreadable,
    while a journal is open)."""
    if not holder and age is not None and age < FRESH_LOCK_SECONDS:
        return "live"
    pid, host = holder.get("pid"), holder.get("host")
    if host == socket.gethostname() and isinstance(pid, int):
        # Pipeline P4 (decided 2026-11-27): a live process on this host may sit between
        # taking the lock and its `begin` line, so only `--break-lock` removes its lock.
        if pid != os.getpid() and process_alive(pid):
            return "live"
        return "stale"
    return "foreign" if journal_open else "stale"


def process_alive(pid: int) -> bool:
    """Whether a process with this ID runs on this host."""
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_process_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # it runs, under another user
    return True


def _windows_process_alive(pid: int) -> bool:  # pragma: no cover - Windows only
    synchronize, still_active = 0x00100000, 259
    query_limited_information = 0x1000
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    handle = kernel32.OpenProcess(synchronize | query_limited_information, False, pid)
    if not handle:
        return kernel32.GetLastError() == 5  # access denied: it exists
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True
        return code.value == still_active
    finally:
        kernel32.CloseHandle(handle)
