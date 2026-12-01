"""The write pipeline (0.1.0:S0012): state tree, atomic writes, journal, write lock, exit 7,
backups, roll-back and `recover`."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from protonotary.build import run as run_build
from protonotary.canonical import digest
from protonotary.errors import ConfigError, ExitCode, WriteBlocked, WriteFailed
from protonotary.project import Project
from protonotary.write import (
    ChangeSet,
    DiskStore,
    FailingStore,
    MemoryStore,
    Operation,
    Pipeline,
)
from protonotary.write.journal import parse_journal
from protonotary.write.recover import recover
from protonotary.write.store import Store, temporary_path

from .conftest import edit


def journals(state: Path) -> dict[str, list[dict[str, Any]]]:
    """Events of every transaction in a state tree, by transaction ID, oldest first by the
    `begin` time (IDs from the same second do not sort by time)."""
    found = {
        folder.name: parse_journal((folder / "journal.ndjson").read_bytes()).events
        for folder in (state / "tx").iterdir()
    }
    return dict(sorted(found.items(), key=lambda item: item[1][0]["ts"]))


def tree(root: Path) -> dict[str, bytes]:
    """Every file below `root` outside the state tree, by relative path."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".protonotary" not in path.relative_to(root).parts
    }


def own_lock() -> bytes:
    """A write lock as this process would leave it; `recover` treats it as stale."""
    holder = {"pid": os.getpid(), "host": socket.gethostname(), "command": "build"}
    return json.dumps(holder).encode()


class Crash(BaseException):
    """Stands for the process dying: the pipeline neither catches nor rolls it back."""


def set_config(project_dir: Path, **values: Any) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(values),
    )


# State tree and journal


def test_build_journals_one_transaction(project_dir: Path, cli) -> None:
    """A writing build leaves a self-ignoring state tree, no lock, and one closed journal:
    begin with the change set, `backup` and `done` per file in order, the lock file last.
    """
    assert cli("build")[0] == ExitCode.SUCCESS
    state = project_dir / ".protonotary"
    assert (state / ".gitignore").read_bytes() == b"*\n"
    assert not (state / "write.lock").exists()
    [(tx, events)] = journals(state).items()
    assert [e["event"] for e in events] == [
        "begin",
        *["backup", "done"] * len(events[0]["ops"]),
        "commit",
        "end",
    ]
    assert [e["seq"] for e in events] == list(range(len(events)))
    assert all(e["v"] == 1 and e["tx"] == tx for e in events)
    begin = events[0]
    assert begin["command"] == "build" and begin["pid"] == os.getpid()
    assert {"host", "version", "ts"} <= set(begin)
    paths = [op["path"] for op in begin["ops"]]
    assert paths[-1] == "protonotary.lock"
    for op, done in zip(begin["ops"], events[2:-2:2], strict=True):
        assert done["path"] == op["path"] and done["op"] == op["op"] == "write"
        assert op["before"] is None
        assert (
            op["after"]
            == done["after"]
            == digest((project_dir / op["path"]).read_bytes())
        )
    assert not list(project_dir.rglob("*.tmp"))


def test_unchanged_build_opens_no_transaction(project_dir: Path, cli) -> None:
    cli("build")
    before = journals(project_dir / ".protonotary")
    assert cli("build")[0] == ExitCode.SUCCESS
    assert journals(project_dir / ".protonotary") == before


def test_check_writes_no_state_tree(project_dir: Path, cli) -> None:
    assert cli("build", "--check")[0] == ExitCode.DRIFT
    assert not (project_dir / ".protonotary").exists()


def test_journal_records_bases_of_changes_and_deletes(project_dir: Path, cli) -> None:
    """`before` is the digest the change was planned on; a delete has no `after`."""
    cli("build")
    lock_before = digest((project_dir / "protonotary.lock").read_bytes())
    removed = "D0002"
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["decisions"].update(
            records=[r for r in d["decisions"]["records"] if r["id"] != removed]
        ),
    )
    code, out, _ = cli("build", "-q")
    assert code == ExitCode.SUCCESS and "removed\t" in out
    events = list(journals(project_dir / ".protonotary").values())[-1]
    ops = {op["path"]: op for op in events[0]["ops"]}
    [deleted] = [op for op in ops.values() if op["op"] == "delete"]
    assert deleted["after"] is None and deleted["before"].startswith("c1:sha256:")
    assert ops["protonotary.lock"]["before"] == lock_before
    assert list(ops)[-1] == "protonotary.lock"
    assert [op["op"] for op in ops.values()][-2] == "delete"


def test_state_key_moves_the_tree_and_leaves_the_digest(project_dir: Path, cli) -> None:
    cli("build")
    set_config(project_dir, state="var/protonotary-state")
    code, _, err = cli("build", "--check")
    assert code == ExitCode.SUCCESS, err
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["decisions"]["core"].update(title="T"),
    )
    assert cli("build")[0] == ExitCode.SUCCESS
    assert (project_dir / "var/protonotary-state/.gitignore").is_file()
    assert len(journals(project_dir / "var/protonotary-state")) == 1


@pytest.mark.parametrize(
    ("values", "setting"),
    [
        ({"state": "../outside"}, "state"),
        ({"state": "."}, "state"),
        ({"state": "out", "lock": "out/protonotary.lock"}, "lock"),
        ({"state": "out", "snapshot": "out/data.json"}, "snapshot"),
        (
            {"state": "docs", "kinds": {"decisions": {"folder": "docs/decisions"}}},
            "folder",
        ),
        (
            {"state": "data", "kinds": {"decisions": {"data": "data/d.yaml"}}},
            "data file",
        ),
        ({"state": "more", "include": ["more/extra.yaml"]}, "data file"),
    ],
)
def test_misplaced_state_tree_is_a_config_error(
    project_dir: Path, cli, values: dict[str, Any], setting: str
) -> None:
    if "include" in values:
        (project_dir / "more").mkdir()
        (project_dir / "more/extra.yaml").write_text("{}\n", encoding="utf-8")
    set_config(project_dir, **values)
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and setting in err, err
    assert not (project_dir / values["state"]).joinpath(".gitignore").exists()


# Blocked writes: exit 7


def test_held_lock_blocks_build(project_dir: Path, cli) -> None:
    state = project_dir / ".protonotary"
    state.mkdir()
    holder = {
        "pid": 4242,
        "host": "elsewhere",
        "command": "build",
        "tx": "T",
        "started": "S",
    }
    (state / "write.lock").write_text(json.dumps(holder), encoding="utf-8")
    code, out, err = cli("build")
    assert code == ExitCode.BLOCKED, err
    assert "pid 4242 on elsewhere" in err and "protonotary recover" in err
    assert tree(project_dir) == {
        "protonotary.yaml": (project_dir / "protonotary.yaml").read_bytes(),
        "pyproject.toml": b"",
    }
    assert out == ""  # refused before any listing
    assert (state / "write.lock").is_file()  # someone else's lock is never removed


def interrupt(project_dir: Path, fail_at: int) -> None:
    """Run a build of the project that crashes at its `fail_at`-th file write (the first one
    is the state tree's `.gitignore`)."""
    store = FailingStore(DiskStore(), fail_at, only="write", error=Crash)
    with pytest.raises(Crash):
        run_build(Project.load(project_dir / "protonotary.yaml"), store=store)


def test_incomplete_journal_blocks_build_and_check(project_dir: Path, cli) -> None:
    interrupt(project_dir, fail_at=3)
    written = tree(project_dir)
    for args in (["build"], ["build", "--check"]):
        code, _, err = cli(*args)
        assert code == ExitCode.BLOCKED, err
        assert "interrupted" in err and "protonotary recover" in err and "open" in err
    assert tree(project_dir) == written
    assert not (project_dir / ".protonotary/write.lock").exists()


def test_changed_base_blocks_before_a_byte(tmp_path: Path) -> None:
    store = MemoryStore({tmp_path / "a": b"old a", tmp_path / "b": b"old b"})
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    changes = ChangeSet()
    changes.write(tmp_path / "a", b"new a", digest(b"old a"))
    changes.write(tmp_path / "b", b"new b", digest(b"planned b"))
    with pytest.raises(WriteBlocked, match="changed since .*: b;"):
        pipeline.apply(changes, command="test")
    assert store.files[tmp_path / "a"] == b"old a"
    assert pipeline.holder() is None and not pipeline.incomplete()


def test_lock_holder_is_named_while_its_journal_is_open(tmp_path: Path) -> None:
    """Another writer mid-transaction: the refusal names it, not an interruption."""
    store = MemoryStore()
    state = tmp_path / ".protonotary"
    store.files[state / "write.lock"] = b'{"pid": 7, "host": "h", "command": "build"}'
    store.files[state / "tx/T/journal.ndjson"] = b'{"event": "begin"}\n'
    with pytest.raises(WriteBlocked, match="held by pid 7 on h"):
        Pipeline(tmp_path, state, store).refuse_if_incomplete()


# Test seams: a failure at every step


def five_files(root: Path) -> tuple[dict[Path, bytes], ChangeSet, dict[Path, bytes]]:
    """Old files, a five-file change set (three writes, a new file, a delete), new files."""
    old = {root / f"f{i}": f"old {i}".encode() for i in range(4)}
    changes = ChangeSet()
    for i in range(3):
        changes.write(root / f"f{i}", f"new {i}".encode(), digest(old[root / f"f{i}"]))
    changes.write(root / "f9", b"created", None)
    changes.delete(root / "f3", digest(old[root / "f3"]))
    new = {
        **{root / f"f{i}": f"new {i}".encode() for i in range(3)},
        root / "f9": b"created",
    }
    return old, changes, new


def project_files(store: MemoryStore, root: Path) -> dict[Path, bytes]:
    return {
        p: b
        for p, b in store.files.items()
        if not p.is_relative_to(root / ".protonotary")
    }


def count_steps(root: Path, old: dict[Path, bytes], changes: ChangeSet) -> int:
    """Store operations of a successful apply of `changes` to `old`."""
    counting = FailingStore(MemoryStore(old))
    Pipeline(root, root / ".protonotary", counting).apply(changes, command="t")
    return counting.count


def test_failure_at_every_step_rolls_back(tmp_path: Path) -> None:
    """A failure at any step leaves the old tree byte for byte, rolled back at once, or the
    new one when only the clean-up after the commit failed (0.1.0:S0012, "Test seams").
    The journal is closed after a roll-back, committed otherwise."""
    old, changes, new = five_files(tmp_path)
    steps = count_steps(tmp_path, old, changes)
    assert steps > 20
    outcomes = set()
    for step in range(1, steps + 1):
        store = MemoryStore(old)
        pipeline = Pipeline(
            tmp_path, tmp_path / ".protonotary", FailingStore(store, step)
        )
        with pytest.raises(WriteFailed) as failure:
            pipeline.apply(changes, command="t")
        message = str(failure.value)
        files = project_files(store, tmp_path)
        plain = Pipeline(tmp_path, tmp_path / ".protonotary", store)
        states = [item.state for item in plain.incomplete()]
        if (
            "rolled back, nothing changed" in message
            or "nothing was written" in message
        ):
            outcome = "old"
            assert files == old and not states, (step, message)
        elif (
            "could not be removed" in message
        ):  # the lock, after the transaction closed
            outcome = "new, locked"
            assert files == new and not states, (step, message)
        else:
            outcome = "new, committed"
            assert "cleaning up" in message, (step, message)
            assert files == new and states == ["committed"], (step, message)
        outcomes.add(outcome)
        assert plain.holder() is None or outcome == "new, locked", step
    assert outcomes == {"old", "new, locked", "new, committed"}


def dead_lock(store: Store, pipeline: Pipeline, pid: int) -> None:
    """Make a lock this process left behind name the ended process `pid`, as a crashed
    writer's lock does."""
    data = store.read(pipeline.lock_path)
    if data is not None:
        holder = {**json.loads(data), "pid": pid}
        store.delete(pipeline.lock_path)
        store.create(pipeline.lock_path, json.dumps(holder).encode())


def stray_temporaries(store: Store, root: Path) -> list[Path]:
    if isinstance(store, MemoryStore):
        found = list(store.files)
    else:
        found = [path for path in root.rglob("*") if path.is_file()]
    return [
        path
        for path in found
        if path.name.endswith(".tmp") and not path.is_relative_to(root / ".protonotary")
    ]


def project_tree(store: Store, root: Path) -> dict[Path, bytes]:
    if isinstance(store, MemoryStore):
        return project_files(store, root)
    return {
        path: path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and not path.is_relative_to(root / ".protonotary")
    }


@pytest.mark.parametrize("kind", ["memory", "disk"])
def test_crash_at_every_step_then_recover(tmp_path: Path, kind: str) -> None:
    """A crash at any step, also halfway through a journal line or a temporary file, then
    `recover`, leaves the old tree or the new one byte for byte, and no incomplete journal.
    Nothing runs after the crash: the lock and temporary files stay behind."""
    old, changes, new = five_files(tmp_path)
    ended = gone_pid()
    outcomes = set()
    left = set()
    for torn in (False, True):
        for step in range(1, count_steps(tmp_path, old, changes) + 1):
            if kind == "memory":
                store: Store = MemoryStore(old)
            else:
                for path in tmp_path.iterdir():
                    if path.is_dir():
                        DiskStore().remove_tree(path)
                    else:
                        path.unlink()
                for path, data in old.items():
                    path.write_bytes(data)
                store = DiskStore(fsync=False)
            failing = FailingStore(store, step, error=Crash, torn=torn, dies=True)
            pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", failing)
            with pytest.raises(Crash):
                pipeline.apply(changes, command="t")
            plain = Pipeline(tmp_path, tmp_path / ".protonotary", store)
            left.add(
                (plain.holder() is not None, bool(stray_temporaries(store, tmp_path)))
            )
            dead_lock(store, plain, ended)
            result = recover(plain)
            assert not result.failed and not result.kept, (torn, step)
            files = project_tree(store, tmp_path)
            outcomes.add((files == new, bool(result.settlements)))
            assert files in (old, new), (torn, step)
            assert not stray_temporaries(store, tmp_path), (torn, step)
            assert not plain.incomplete() and plain.holder() is None, (torn, step)
            for name in store.names(plain.tx_folder):
                assert not plain.reading(name).damaged, (torn, step)
            assert not recover(plain).acted, (torn, step)
    # old and new trees, each with and without a transaction to settle
    assert outcomes == {(False, False), (False, True), (True, False), (True, True)}
    # crashes that left the lock, and ones that left a temporary file too
    assert {(True, False), (True, True)} <= left


def test_crash_at_every_step_of_recover(tmp_path: Path) -> None:
    """`recover` itself crashing at any step, also mid-line, then `recover` again: the old
    tree byte for byte and a closed journal."""
    old, changes, _ = five_files(tmp_path)
    state = tmp_path / ".protonotary"
    ended = gone_pid()

    def interrupted() -> MemoryStore:
        store = MemoryStore(old)
        # appends: begin, then backup and done for five operations, then commit (crash)
        failing = FailingStore(store, 12, only="append", error=Crash, dies=True)
        with pytest.raises(Crash):
            Pipeline(tmp_path, state, failing).apply(changes, command="t")
        dead_lock(store, Pipeline(tmp_path, state, store), ended)
        return store

    counting = FailingStore(interrupted())
    recover(Pipeline(tmp_path, state, counting))
    assert counting.count > 15
    for torn in (False, True):
        for step in range(1, counting.count + 1):
            store = interrupted()
            failing = FailingStore(store, step, error=Crash, torn=torn, dies=True)
            with pytest.raises(Crash):
                recover(Pipeline(tmp_path, state, failing))
            plain = Pipeline(tmp_path, state, store)
            dead_lock(store, plain, ended)
            result = recover(plain)
            assert not result.failed, (torn, step, result.failed)
            assert project_files(store, tmp_path) == old, (torn, step)
            assert not plain.incomplete() and plain.holder() is None, (torn, step)


def test_recover_after_a_failed_roll_back(tmp_path: Path) -> None:
    """When the roll-back fails too, the journal stays incomplete and `recover` ends it."""
    old, changes, _ = five_files(tmp_path)
    store = MemoryStore(old)
    # file writes: 1 .gitignore, 2 f0, 3 f1 (fails), 4 restoring f0 (fails)
    failing = FailingStore(store, {3, 4}, only="write")
    with pytest.raises(
        WriteFailed, match="rolling back failed too.*protonotary recover"
    ):
        Pipeline(tmp_path, tmp_path / ".protonotary", failing).apply(
            changes, command="t"
        )
    plain = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    assert [item.state for item in plain.incomplete()] == ["rolling_back"]
    assert project_files(store, tmp_path) != old
    result = recover(plain)
    [settlement] = result.settlements
    assert [(step.action, step.path) for step in settlement.steps] == [
        ("restored", "f0")
    ]
    assert project_files(store, tmp_path) == old and not plain.incomplete()


def test_build_failure_blocks_the_next_build(project_dir: Path) -> None:
    interrupt(project_dir, fail_at=4)
    with pytest.raises(WriteBlocked, match="interrupted"):
        run_build(Project.load(project_dir / "protonotary.yaml"))


def test_last_three_transactions_are_kept(tmp_path: Path) -> None:
    store = MemoryStore()
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    ids = []
    for i in range(5):
        changes = ChangeSet()
        before = store.read(tmp_path / "f")
        changes.write(
            tmp_path / "f", str(i).encode(), digest(before) if before else None
        )
        ids.append(pipeline.apply(changes, command="t"))
    assert store.names(tmp_path / ".protonotary/tx") == sorted(ids[-3:])


# Journal reading and atomic files


@pytest.mark.parametrize(
    ("lines", "state"),
    [
        ([], "closed"),
        (["begin"], "open"),
        (["begin", "done"], "open"),
        (["begin", "done", "commit"], "committed"),
        (["begin", "done", "rollback", "restored"], "rolling_back"),
        (["begin", "done", "commit", "end"], "closed"),
    ],
)
def test_journal_states(lines: list[str], state: str) -> None:
    data = b"".join(json.dumps({"event": e}).encode() + b"\n" for e in lines)
    assert parse_journal(data).state == state


def test_cut_off_and_damaged_journal_lines() -> None:
    end = json.dumps({"event": "end"}).encode()
    begin = json.dumps({"event": "begin"}).encode()
    assert parse_journal(begin + b"\n" + end[:5]).state == "open"
    assert not parse_journal(begin + b"\n" + end[:5]).damaged
    reading = parse_journal(b"garbage\n" + end + b"\n")
    assert reading.state == "closed" and reading.damaged == [1]
    assert parse_journal(b"garbage\n").state == "open"
    assert parse_journal(begin[:4]).state == "closed"


def test_disk_write_is_atomic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "sub" / "file.md"
    DiskStore().write(target, b"one", "tx1")
    assert target.read_bytes() == b"one"

    def refuse(*_: Any) -> None:
        raise PermissionError("held open")

    monkeypatch.setattr(os, "replace", refuse)
    with pytest.raises(PermissionError):
        DiskStore().write(target, b"two", "tx2")
    assert target.read_bytes() == b"one"
    assert not temporary_path(target, "tx2").exists()
    assert sorted(p.name for p in target.parent.iterdir()) == ["file.md"]


def test_disk_create_is_exclusive(tmp_path: Path) -> None:
    """The file appears with all its bytes at once, through a temporary file and a link."""
    DiskStore().create(tmp_path / "lock", b"1")
    with pytest.raises(FileExistsError):
        DiskStore().create(tmp_path / "lock", b"2")
    assert (tmp_path / "lock").read_bytes() == b"1"
    assert [path.name for path in tmp_path.iterdir()] == ["lock"]


def test_disk_create_without_hard_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_links(*_: Any) -> None:
        raise PermissionError("no hard links here")

    monkeypatch.setattr(os, "link", no_links)
    DiskStore().create(tmp_path / "lock", b"1")
    with pytest.raises(FileExistsError):
        DiskStore().create(tmp_path / "lock", b"2")
    assert (tmp_path / "lock").read_bytes() == b"1"
    assert [path.name for path in tmp_path.iterdir()] == ["lock"]


def test_disk_flushes_every_new_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each folder a write creates is flushed into its parent, from the deepest up."""
    synced: list[Path] = []
    monkeypatch.setattr(
        DiskStore, "_sync_folder", lambda _, folder: synced.append(folder)
    )
    DiskStore().write(tmp_path / "a/b/c/file", b"x", "t")
    assert synced == [tmp_path / "a/b", tmp_path / "a", tmp_path, tmp_path / "a/b/c"]
    synced.clear()
    DiskStore().append(tmp_path / "a/b/c/more", b"x")
    assert synced == [tmp_path / "a/b/c"]  # only the new file's entry


# Backups, roll-back and recover on disk


def crash_rebuild(project_dir: Path, cli, fail_at: int | None = 2) -> dict[str, bytes]:
    """Build, change two records and delete a third, then crash the next build at its
    `fail_at`-th file write, or let it run with `None`; returns the tree before it."""
    assert cli("build")[0] == ExitCode.SUCCESS
    before = tree(project_dir)

    def change(data: dict[str, Any]) -> None:
        records = data["decisions"]["records"]
        records[0]["title"] = "Changed First"
        records[1]["title"] = "Changed Second"
        records.pop()

    edit(project_dir / "protonotary.yaml", change)
    before["protonotary.yaml"] = (project_dir / "protonotary.yaml").read_bytes()
    if fail_at is None:
        assert cli("build")[0] == ExitCode.SUCCESS
    else:
        interrupt(project_dir, fail_at)
    return before


def test_backups_hold_what_a_build_replaced(project_dir: Path, cli) -> None:
    """Every overwritten or deleted file is in the transaction's backup folder."""
    before = crash_rebuild(project_dir, cli, fail_at=None)
    [*_, (tx, events)] = journals(project_dir / ".protonotary").items()
    backup = project_dir / ".protonotary/tx" / tx / "backup"
    replaced = [e for e in events if e["event"] == "backup" and e["before"] is not None]
    assert {e["op"] for e in replaced} == {"write", "delete"}
    for entry in replaced:
        assert (backup / entry["path"]).read_bytes() == before[entry["path"]]


def test_recover_rolls_back_an_interrupted_build(project_dir: Path, cli) -> None:
    before = crash_rebuild(project_dir, cli)
    assert tree(project_dir) != before
    code, out, err = cli("recover", "--check")
    assert code == ExitCode.DRIFT and out.startswith("restored\t"), err
    assert "would roll back" in err
    code, out, err = cli("recover")
    assert code == ExitCode.SUCCESS, err
    assert out.startswith("restored\tarch/decisions/") and "rolled back" in err
    assert tree(project_dir) == before
    code, out, err = cli("recover")
    assert code == ExitCode.SUCCESS and out == "" and "nothing to recover" in err
    assert cli("build")[0] == ExitCode.SUCCESS  # the build redoes the work
    assert cli("build", "--check")[0] == ExitCode.SUCCESS


def test_recover_keeps_a_file_changed_since(project_dir: Path, cli) -> None:
    """A file edited after the crash is kept, its backup beside it, exit 1; the journal
    is settled, so the next `recover` has nothing to do."""
    before = crash_rebuild(project_dir, cli, fail_at=3)
    [*_, (tx, events)] = journals(project_dir / ".protonotary").items()
    [first, *_] = [e["path"] for e in events if e["event"] == "done"]
    (project_dir / first).write_text("edited by hand\n", encoding="utf-8")
    code, out, err = cli("recover", "--check")
    assert code == ExitCode.DRIFT and f"kept\t{first}\n" in out and "would go in" in err
    code, out, err = cli("recover")
    assert code == ExitCode.CONFIG
    assert f"kept\t{first}\n" in out and "restored\t" in out
    assert f"kept: {first} changed since transaction {tx}" in err
    beside = project_dir / (first + ".protonotary-backup")
    assert beside.read_bytes() == before[first]
    assert (project_dir / first).read_text("utf-8") == "edited by hand\n"
    assert cli("recover")[0] == ExitCode.SUCCESS


def test_recover_fails_on_a_damaged_backup(project_dir: Path, cli) -> None:
    crash_rebuild(project_dir, cli, fail_at=3)
    [*_, (tx, events)] = journals(project_dir / ".protonotary").items()
    [first, *_] = [e["path"] for e in events if e["event"] == "done"]
    (project_dir / ".protonotary/tx" / tx / "backup" / first).write_bytes(b"damaged")
    code, _, err = cli("recover")
    assert code == ExitCode.CONFIG and "missing or damaged" in err
    assert "journal stays incomplete" in err
    assert cli("build")[0] == ExitCode.BLOCKED


def test_recover_finishes_a_committed_transaction(project_dir: Path, cli) -> None:
    """Interrupted after the commit: the new files stay, only the clean-up is done."""
    cli("build")
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["decisions"]["records"][0].update(title="Changed"),
    )
    store = FailingStore(DiskStore(), 1, only="remove_tree", error=Crash)
    for _ in range(3):  # three closed transactions, so the next build prunes
        (project_dir / "f").write_text("x", encoding="utf-8")
        Pipeline(project_dir, project_dir / ".protonotary").apply(
            ChangeSet([Operation("delete", project_dir / "f", digest(b"x"))]),
            command="t",
        )
    with pytest.raises(Crash):
        run_build(Project.load(project_dir / "protonotary.yaml"), store=store)
    after = tree(project_dir)
    code, out, err = cli("recover")
    assert code == ExitCode.SUCCESS and out == "" and "finished its clean-up" in err
    assert tree(project_dir) == after
    assert len(journals(project_dir / ".protonotary")) == 3


def write_lock(project_dir: Path, **holder: Any) -> Path:
    state = project_dir / ".protonotary"
    state.mkdir(exist_ok=True)
    lock = state / "write.lock"
    lock.write_text(json.dumps(holder), encoding="utf-8")
    return lock


def gone_pid() -> int:
    """The ID of a process that has ended."""
    done = subprocess.run(
        [sys.executable, "-c", "import os; print(os.getpid())"],
        capture_output=True,
        check=True,
        text=True,
    )
    return int(done.stdout)


def test_recover_removes_a_stale_lock(project_dir: Path, cli) -> None:
    lock = write_lock(project_dir, pid=gone_pid(), host=socket.gethostname())
    assert cli("recover", "--check")[0] == ExitCode.DRIFT and lock.exists()
    code, out, err = cli("recover")
    assert code == ExitCode.SUCCESS and out == "unlocked\t.protonotary/write.lock\n"
    assert "removed the stale lock" in err and not lock.exists()


def test_running_writer_blocks_recover_unless_break_lock(
    project_dir: Path, cli
) -> None:
    """A lock naming a running process stays, unless the user says it is no writer: after
    a restart, its process ID may belong to another program (pipeline P4)."""
    pid = os.getppid()
    lock = write_lock(project_dir, pid=pid, host=socket.gethostname())
    for args in (["recover"], ["recover", "--check"]):
        code, out, err = cli(*args)
        assert code == ExitCode.BLOCKED and not out, err
        assert f"pid {pid} " in err and "still running" in err and "--break-lock" in err
    assert lock.exists()
    code, out, err = cli("recover", "--break-lock")
    assert (
        code == ExitCode.SUCCESS and out == "unlocked\t.protonotary/write.lock\n"
    ), err
    assert not lock.exists()


def test_unreadable_lock_is_live_while_young(tmp_path: Path) -> None:
    """A lock that cannot be read may be one a writer is creating right now."""
    store = MemoryStore()
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    store.files[pipeline.lock_path] = b""
    store.ages[pipeline.lock_path] = 1.0
    with pytest.raises(WriteBlocked, match="still running"):
        recover(pipeline)
    assert recover(pipeline, break_lock=True).lock is not None
    assert pipeline.holder() is None
    store.files[pipeline.lock_path] = b""
    store.ages[pipeline.lock_path] = 60.0
    assert recover(pipeline).lock is not None and pipeline.holder() is None


def test_lock_is_removed_only_by_its_owner(tmp_path: Path) -> None:
    """Releasing leaves a lock someone else took meanwhile; `recover` removes a stale lock
    only while it is the one it judged."""
    store = MemoryStore()
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    pipeline.take_lock("recover")
    other = b'{"pid": 7, "host": "elsewhere"}'
    store.files[pipeline.lock_path] = other
    pipeline.release_lock()
    assert store.files[pipeline.lock_path] == other

    class Swapping(FailingStore):
        """Another process takes the lock between recover's two looks at it."""

        def names(self, folder: Path) -> list[str]:
            store.files[pipeline.lock_path] = b'{"pid": 8, "host": "elsewhere"}'
            return super().names(folder)

    store.files[pipeline.lock_path] = own_lock()
    with pytest.raises(WriteBlocked, match="changed while recover looked"):
        recover(Pipeline(tmp_path, tmp_path / ".protonotary", Swapping(store)))
    assert b'"pid": 8' in store.files[pipeline.lock_path]


def test_lock_from_another_host_needs_break_lock(project_dir: Path, cli) -> None:
    """While a journal is open; without one, the lock is stale (0.1.0:S0012)."""
    before = crash_rebuild(project_dir, cli)
    lock = write_lock(project_dir, pid=1, host="elsewhere", command="build")
    code, out, err = cli("recover")
    assert code == ExitCode.BLOCKED and "--break-lock" in err and not out
    assert lock.exists()
    code, out, err = cli("recover", "--break-lock")
    assert code == ExitCode.SUCCESS and out.startswith("unlocked\t"), err
    assert tree(project_dir) == before and not lock.exists()
    write_lock(project_dir, pid=1, host="elsewhere")
    assert cli("recover")[0] == ExitCode.SUCCESS


def test_doctor_and_reading_commands_report_an_interrupted_write(
    project_dir: Path, cli
) -> None:
    crash_rebuild(project_dir, cli)
    code, out, _ = cli("doctor")
    assert code == ExitCode.CONFIG
    assert "problem: transaction " in out and "protonotary recover" in out
    code, out, err = cli("hash", "D0001")
    assert code == ExitCode.SUCCESS and out.startswith("D0001\t")
    assert "warning: transaction " in err and "protonotary recover" in err
    cli("recover")
    write_lock(project_dir, pid=os.getppid(), host=socket.gethostname())
    code, out, _ = cli("doctor")
    assert "note: the write lock" in out and "still running" in out
    write_lock(project_dir, pid=gone_pid(), host=socket.gethostname())
    code, out, _ = cli("doctor")
    assert code == ExitCode.CONFIG and "problem: the write lock" in out


def test_failed_build_rolls_back_at_once(project_dir: Path, cli) -> None:
    """An I/O failure mid-build: exit 6, the old tree byte for byte, nothing blocked."""
    assert cli("build")[0] == ExitCode.SUCCESS
    edit(
        project_dir / "protonotary.yaml",
        lambda d: [
            r.update(title=f"Changed {r['id']}") for r in d["decisions"]["records"]
        ],
    )
    before = tree(project_dir)
    store = FailingStore(DiskStore(), 3, only="write")
    with pytest.raises(WriteFailed, match="rolled back, nothing changed") as failure:
        run_build(Project.load(project_dir / "protonotary.yaml"), store=store)
    assert failure.value.code == ExitCode.INTERNAL
    assert "recover" not in str(failure.value)
    assert tree(project_dir) == before
    [*_, (_, events)] = journals(project_dir / ".protonotary").items()
    names = [e["event"] for e in events]
    assert names[-1] == "end" and "rollback" in names and names.count("restored") == 2
    assert cli("build")[0] == ExitCode.SUCCESS


# A file changed while the transaction runs (review pipeline-a1 G-1)


class EditsOn(FailingStore):
    """An editor saves `victim` right before the pipeline's `op` (`link` or `move`) on
    `trigger`: after the bases were checked, before the file is changed."""

    def __init__(self, inner: Store, op: str, trigger: Path, victim: Path) -> None:
        super().__init__(inner)
        self.op, self.trigger, self.victim = op, trigger, victim

    def _edit(self, op: str, path: Path) -> None:
        if (op, path) == (self.op, self.trigger):
            self.op = ""
            self.inner.write(self.victim, b"USER EDIT", "editor")

    def link(self, source: Path, target: Path) -> None:
        self._edit("link", source)
        super().link(source, target)

    def move(self, source: Path, target: Path) -> None:
        self._edit("move", source)
        super().move(source, target)


@pytest.mark.parametrize("kind", ["memory", "disk"])
@pytest.mark.parametrize(
    ("op", "trigger", "victim"),
    [
        ("link", "f1", "f1"),  # rewritten in place before its backup
        ("move", "f3", "f3"),  # rewritten before the delete takes it
        ("link", "f1", "f9"),  # created where the transaction creates a file
    ],
)
def test_file_edited_during_apply_is_never_overwritten(
    tmp_path: Path, kind: str, op: str, trigger: str, victim: str
) -> None:
    """Exit 7 naming the file, the earlier files rolled back, the edit kept, the journal
    closed and the lock gone."""
    old, changes, _ = five_files(tmp_path)
    if kind == "memory":
        store: Store = MemoryStore(old)
    else:
        for path, data in old.items():
            path.write_bytes(data)
        store = DiskStore(fsync=False)
    editing = EditsOn(store, op, tmp_path / trigger, tmp_path / victim)
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", editing)
    with pytest.raises(WriteBlocked, match=f"changed since .*: {victim};") as blocked:
        pipeline.apply(changes, command="t")
    assert "rolled back, nothing changed" in str(blocked.value)
    assert project_tree(store, tmp_path) == {**old, tmp_path / victim: b"USER EDIT"}
    plain = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    assert not plain.incomplete() and plain.holder() is None
    assert not recover(plain).acted


# Confined targets (review pipeline-a1 m-1)


def test_targets_are_confined_by_resolved_path(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "x.md").write_bytes(b"old")
    pipeline = Pipeline(root, root / ".protonotary")
    changes = ChangeSet()
    changes.write(root / "sub/../x.md", b"new", digest(b"old"))
    tx = pipeline.apply(changes, command="t")
    assert tx is not None and (root / "x.md").read_bytes() == b"new"
    [entry] = pipeline.reading(tx).backups
    assert entry["path"] == "x.md"
    assert (root / ".protonotary/tx" / tx / "backup/x.md").read_bytes() == b"old"
    for target in (
        root / "sub/../../outside.md",
        tmp_path / "outside.md",
        root / ".protonotary/tx/journal.ndjson",
        root / "sub/../.protonotary/write.lock",
        root / "sub/..",
    ):
        changes = ChangeSet()
        changes.write(target, b"x", None)
        with pytest.raises(ConfigError, match="write target"):
            pipeline.apply(changes, command="t")
    assert not (tmp_path / "outside.md").exists() and pipeline.holder() is None


# Kept files and damaged journals (review pipeline-a1 m-2, open question P1)


def crash_after_first_done(store: Store, root: Path, old: bytes, new: bytes) -> None:
    """Write `new` over `old` in `f.md` and create `g.md`; crash after `f.md` is done."""
    changes = ChangeSet()
    changes.write(root / "f.md", new, digest(old))
    changes.write(root / "g.md", b"g", None)
    # appends: begin, backup f.md, done f.md, backup g.md (crash)
    failing = FailingStore(store, 4, only="append", error=Crash, dies=True)
    with pytest.raises(Crash):
        Pipeline(root, root / ".protonotary", failing).apply(changes, command="t")


def test_second_kept_file_never_overwrites_the_first_backup(tmp_path: Path) -> None:
    store = MemoryStore({tmp_path / "f.md": b"v1"})
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    besides = []
    for old, new, edit_ in ((b"v1", b"v2", b"edit 1"), (b"edit 1", b"v3", b"edit 2")):
        crash_after_first_done(store, tmp_path, old, new)
        store.files[tmp_path / "f.md"] = edit_
        [step] = recover(pipeline).kept
        besides.append(step.beside)
    tx = besides[1].split(".")[2]
    assert besides == ["f.md.protonotary-backup", f"f.md.{tx}.protonotary-backup"]
    assert store.files[tmp_path / "f.md.protonotary-backup"] == b"v1"
    assert store.files[tmp_path / f"f.md.{tx}.protonotary-backup"] == b"edit 1"


def damage_line(store: MemoryStore, pipeline: Pipeline, event: str) -> str:
    """Overwrite the first journal line of `event` with garbage; returns the tx."""
    [tx] = store.names(pipeline.tx_folder)
    path = pipeline.tx_folder / tx / "journal.ndjson"
    lines = store.files[path].split(b"\n")
    number = next(
        i for i, line in enumerate(lines) if f'"event":"{event}"'.encode() in line
    )
    lines[number] = b"x" * len(lines[number])
    store.files[path] = b"\n".join(lines)
    return tx


def test_damaged_backup_line_is_never_settled_silently(tmp_path: Path) -> None:
    """Recover puts back what the readable lines name, keeps the file a damaged line hid,
    names it and leaves the journal for a person: exit 1, never 0 with a mixed tree."""
    old = {tmp_path / f"{n}.md": f"old {n}".encode() for n in "ab"}
    store = MemoryStore(old)
    changes = ChangeSet()
    for n in "ab":
        changes.write(
            tmp_path / f"{n}.md", f"new {n}".encode(), digest(old[tmp_path / f"{n}.md"])
        )
    # appends: begin, backup a, done a, backup b, done b, commit (crash)
    failing = FailingStore(store, 6, only="append", error=Crash, dies=True)
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    with pytest.raises(Crash):
        Pipeline(tmp_path, tmp_path / ".protonotary", failing).apply(
            changes, command="t"
        )
    tx = damage_line(store, pipeline, "backup")
    for _ in range(2):  # the same outcome again: nothing settles it on its own
        result = recover(pipeline)
        [settlement] = result.failed
        assert "line 2 of its journal is damaged" in str(settlement.failed)
        assert "a.md (its earlier content in a.md.protonotary-backup)" in str(
            settlement.failed
        )
        assert f"remove .protonotary/tx/{tx}" in str(settlement.failed)
        assert store.files[tmp_path / "a.md"] == b"new a"
        assert store.files[tmp_path / "a.md.protonotary-backup"] == b"old a"
        assert store.files[tmp_path / "b.md"] == b"old b"
        assert [item.state for item in pipeline.incomplete()] == ["rolling_back"]
    store.remove_tree(pipeline.tx_folder / tx)
    assert not pipeline.incomplete()


def test_damaged_begin_line_names_the_backups(tmp_path: Path) -> None:
    store = MemoryStore({tmp_path / "f.md": b"v1"})
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    crash_after_first_done(store, tmp_path, b"v1", b"v2")
    tx = damage_line(store, pipeline, "begin")
    result = recover(pipeline, check=True)
    [settlement] = result.failed
    assert "files it changed are unknown" in str(settlement.damaged)
    assert f".protonotary/tx/{tx}/backup" in str(settlement.damaged)
    result = recover(pipeline)
    assert (
        result.failed and store.files[tmp_path / "f.md"] == b"v1"
    )  # its line was readable
    assert pipeline.incomplete()


def test_damaged_line_that_hides_nothing_is_settled(tmp_path: Path) -> None:
    """A damaged `done` line: every backup line is readable, so the roll-back is whole."""
    store = MemoryStore({tmp_path / "f.md": b"v1"})
    pipeline = Pipeline(tmp_path, tmp_path / ".protonotary", store)
    crash_after_first_done(store, tmp_path, b"v1", b"v2")
    damage_line(store, pipeline, "done")
    result = recover(pipeline)
    assert not result.failed and not result.kept
    assert store.files[tmp_path / "f.md"] == b"v1" and not pipeline.incomplete()


def test_recover_check_exits_1_on_a_damaged_journal(project_dir: Path, cli) -> None:
    before = crash_rebuild(project_dir, cli, fail_at=3)
    [*_, (tx, _)] = journals(project_dir / ".protonotary").items()
    journal = project_dir / ".protonotary/tx" / tx / "journal.ndjson"
    lines = journal.read_bytes().split(b"\n")
    lines[1] = b"x" * len(lines[1])  # the first `backup` line
    journal.write_bytes(b"\n".join(lines))
    for args in (["recover", "--check"], ["recover"]):
        code, _, err = cli(*args)
        assert code == ExitCode.CONFIG and "journal is damaged" in err, err
        assert "journal stays incomplete" in err
    assert cli("build")[0] == ExitCode.BLOCKED
    assert tree(project_dir) != before
