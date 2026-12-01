"""The journal of a write transaction (0.1.0:S0012, "Journal").

One JSON object per line, UTF-8, LF, appended and flushed to disk before the step it announces
or after the step it confirms. The last events give the transaction's state: no journal or
`end` is closed, `begin` without `commit` is open, `commit` without `end` is committed, and
`rollback` without `end` is rolling back. Every state but closed is an incomplete journal.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from .store import Store

JOURNAL_VERSION = 1
"""Format version of the journal, the `v` field of every line."""

JOURNAL_NAME = "journal.ndjson"

State = Literal["closed", "open", "committed", "rolling_back"]

STATE_TEXT: dict[State, str] = {
    "closed": "closed",
    "open": "open (interrupted while writing)",
    "committed": "committed (interrupted while cleaning up)",
    "rolling_back": "rolling back (interrupted while undoing)",
}


def timestamp() -> str:
    """UTC time with microseconds, as journal lines and lock files carry it."""
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass
class JournalReading:
    """What a journal file says."""

    events: list[dict[str, Any]]
    """Complete lines in order; a last line cut off by a crash is left out, a damaged line
    reads as `{"event": "damaged"}`."""

    torn: bool = False
    """Whether the file ends in a line cut off by a crash."""

    damaged: list[int] = field(default_factory=list)
    """Numbers (from 1) of complete lines that are not a JSON object: bit rot or an edit,
    never a crash, since a resumed journal drops a cut-off line before it appends."""

    @property
    def state(self) -> State:
        names = {event.get("event") for event in self.events}
        if "end" in names:
            return "closed"
        if "rollback" in names:
            return "rolling_back"
        if "commit" in names:
            return "committed"
        if "begin" in names or "damaged" in names:
            return "open"
        return "closed"

    @property
    def begin(self) -> dict[str, Any] | None:
        """The `begin` event, if the journal got that far."""
        return next((e for e in self.events if e.get("event") == "begin"), None)

    @property
    def backups(self) -> list[dict[str, Any]]:
        """The operations backed up so far, in order, as `op`, `path`, `before`, `after`."""
        return [
            {key: event.get(key) for key in ("op", "path", "before", "after")}
            for event in self.events
            if event.get("event") == "backup" and isinstance(event.get("path"), str)
        ]

    @property
    def restored(self) -> set[str]:
        """Paths with a `restored` line: put back already, or never changed."""
        return {
            str(event.get("path"))
            for event in self.events
            if event.get("event") == "restored"
        }

    @property
    def next_seq(self) -> int:
        """The `seq` of a line appended now."""
        numbers = [e["seq"] for e in self.events if isinstance(e.get("seq"), int)]
        return max(numbers, default=-1) + 1


def parse_journal(data: bytes | None) -> JournalReading:
    """Read a journal's bytes. A last line without its LF was cut off and is ignored; a
    complete line that is not a JSON object is damaged, which keeps the journal incomplete
    unless it has an `end`; `recover` then rolls back only what the readable lines name.
    """
    if not data:
        return JournalReading(events=[])
    lines = data.split(b"\n")
    torn = lines[-1] != b""
    events: list[dict[str, Any]] = []
    damaged = []
    for number, line in enumerate(lines[:-1], start=1):
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if not isinstance(event, dict):
            # Pipeline P1 (decided 2026-11-27): a damaged line keeps the transaction
            # incomplete, and `recover` settles it only as far as it is safe.
            damaged.append(number)
            event = {"event": "damaged"}
        events.append(event)
    return JournalReading(events=events, torn=torn, damaged=damaged)


class Journal:
    """Appends the events of one transaction to `tx/<id>/journal.ndjson`."""

    def __init__(
        self, store: Store, folder: Path, tx: str, *, seq: int = 0, torn: bool = False
    ) -> None:
        """A journal to append to; `seq` continues an existing one, `torn` says that it ends
        in a cut-off line, which the next line replaces."""
        self.store = store
        self.path = folder / JOURNAL_NAME
        self.tx = tx
        self.seq = seq
        self.torn = torn

    def event(self, name: str, **fields: Any) -> None:
        """Append one event and flush it to disk."""
        line = {
            "v": JOURNAL_VERSION,
            "tx": self.tx,
            "seq": self.seq,
            "ts": timestamp(),
            "event": name,
            **fields,
        }
        data = (
            json.dumps(line, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
        )
        if self.torn:
            # drop the cut-off line, atomically, so that it never reads as a damaged one
            old = self.store.read(self.path) or b""
            kept = old[: old.rfind(b"\n") + 1]
            self.store.write(self.path, kept + data, "resume")
        else:
            self.store.append(self.path, data)
        self.torn = False
        self.seq += 1

    def begin(self, operations: Sequence[dict[str, Any]], **who: Any) -> None:
        """The first event: the whole change set, and who applies it."""
        self.event("begin", ops=list(operations), **who)
