"""File access of the write pipeline (0.1.0:S0012, "Test seams").

The pipeline touches files only through a `Store`. `DiskStore` writes each file atomically: a
temporary file in the target folder, flushed to disk and renamed onto the target, then the folder
flushed on POSIX. `MemoryStore` keeps files in a dictionary, and `FailingStore` fails the n-th
operation of the store it wraps, so tests can interrupt a transaction at every step.
"""

import errno
import os
import secrets
import shutil
import time
from collections.abc import Collection
from pathlib import Path
from typing import Protocol

REPLACE_ATTEMPTS = 5
"""Attempts at renaming onto a target on Windows, where a file held open refuses it."""

REPLACE_DELAY = 0.1
"""Seconds between those attempts."""


class Store(Protocol):
    """The file operations the write pipeline uses; every path is absolute."""

    def read(self, path: Path) -> bytes | None:
        """The file's bytes, or `None` when it does not exist."""

    def write(self, path: Path, data: bytes, tag: str) -> None:
        """Replace the file atomically, creating its folders; `tag` names the temporary file
        (`.<name>.<tag>.tmp` beside the target)."""

    def append(self, path: Path, data: bytes) -> None:
        """Append to the file, creating it and its folders, and flush it to disk."""

    def create(self, path: Path, data: bytes) -> None:
        """Create the file exclusively, with all its bytes at once; `FileExistsError` when it
        exists."""

    def delete(self, path: Path) -> None:
        """Remove the file if it exists."""

    def link(self, source: Path, target: Path) -> None:
        """Make `target` a new name for `source`'s current bytes, creating its folders: a hard
        link, else a copy flushed to disk. A later atomic write of `source` leaves it alone.
        """

    def move(self, source: Path, target: Path) -> None:
        """Rename `source` onto `target`, creating its folders; a copy and delete across
        file systems."""

    def names(self, folder: Path) -> list[str]:
        """Names of the entries of a folder, sorted; empty when it does not exist."""

    def age(self, path: Path) -> float | None:
        """Seconds since the file last changed; `None` when it does not exist."""

    def remove_tree(self, folder: Path) -> None:
        """Remove a folder and everything in it."""


def temporary_path(path: Path, tag: str) -> Path:
    """The temporary file a write of `path` goes through."""
    return path.with_name(f".{path.name}.{tag}.tmp")


class DiskStore:
    """The real file system. `fsync=False` skips flushing to disk; for measurements only, the
    pipeline always flushes (0.1.0:S0012)."""

    def __init__(self, *, fsync: bool = True) -> None:
        self.fsync = fsync

    def read(self, path: Path) -> bytes | None:
        try:
            return path.read_bytes()
        except FileNotFoundError:
            return None

    def write(self, path: Path, data: bytes, tag: str) -> None:
        self._make_folders(path.parent)
        temporary = temporary_path(path, tag)
        try:
            with temporary.open("wb") as stream:
                stream.write(data)
                stream.flush()
                if self.fsync:
                    os.fsync(stream.fileno())
            _replace(temporary, path)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        self._sync_folder(path.parent)

    def append(self, path: Path, data: bytes) -> None:
        self._make_folders(path.parent)
        new = not path.exists()
        with path.open("ab") as stream:
            stream.write(data)
            stream.flush()
            if self.fsync:
                os.fsync(stream.fileno())
        if new:
            self._sync_folder(path.parent)

    def create(self, path: Path, data: bytes) -> None:
        """Write a temporary file, flush it, then hard-link it to `path`, which fails when
        `path` exists: the file never exists half written (an empty lock would read as a
        stale one). Where hard links are not supported, an exclusive create and write.
        """
        self._make_folders(path.parent)
        temporary = temporary_path(path, f"{os.getpid()}-{secrets.token_hex(3)}")
        try:
            self._create_exclusive(temporary, data)
            try:
                os.link(temporary, path)
            except FileExistsError:
                raise
            except OSError:
                self._create_exclusive(path, data)
        finally:
            temporary.unlink(missing_ok=True)
        self._sync_folder(path.parent)

    def _create_exclusive(self, path: Path, data: bytes) -> None:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        descriptor = os.open(path, flags, 0o644)
        try:
            os.write(descriptor, data)
            if self.fsync:
                os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def delete(self, path: Path) -> None:
        path.unlink(missing_ok=True)
        self._sync_folder(path.parent)

    def link(self, source: Path, target: Path) -> None:
        self._make_folders(target.parent)
        target.unlink(missing_ok=True)  # left by an earlier, interrupted attempt
        try:
            os.link(source, target)
        except OSError:
            self._copy(source, target)
        self._sync_folder(target.parent)

    def move(self, source: Path, target: Path) -> None:
        self._make_folders(target.parent)
        try:
            _replace(source, target)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            self._copy(source, target)
            source.unlink()
        self._sync_folder(target.parent)
        self._sync_folder(source.parent)

    def _copy(self, source: Path, target: Path) -> None:
        with source.open("rb") as reading, target.open("wb") as stream:
            shutil.copyfileobj(reading, stream)
            stream.flush()
            if self.fsync:
                os.fsync(stream.fileno())

    def names(self, folder: Path) -> list[str]:
        try:
            return sorted(entry.name for entry in folder.iterdir())
        except FileNotFoundError:
            return []

    def age(self, path: Path) -> float | None:
        try:
            return time.time() - path.stat().st_mtime
        except FileNotFoundError:
            return None

    def remove_tree(self, folder: Path) -> None:
        shutil.rmtree(folder)

    def _make_folders(self, folder: Path) -> None:
        """Create `folder` and its missing parents, and flush each new entry to disk, from
        the deepest up: a new file is only as durable as the folders that lead to it."""
        if folder.is_dir():
            return
        missing = []
        current = folder
        while not current.exists() and current != current.parent:
            missing.append(current)
            current = current.parent
        folder.mkdir(parents=True, exist_ok=True)
        for created in missing:
            self._sync_folder(created.parent)

    def _sync_folder(self, folder: Path) -> None:
        """Flush a folder's entries to disk (POSIX only; Windows cannot open a folder)."""
        if not self.fsync or os.name == "nt" or not folder.is_dir():
            return
        descriptor = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _replace(source: Path, target: Path) -> None:
    """`os.replace`, retried a few times on Windows, where a file held open refuses it."""
    attempts = REPLACE_ATTEMPTS if os.name == "nt" else 1
    for attempt in range(attempts):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(REPLACE_DELAY)


class MemoryStore:
    """Files in a dictionary, for tests; folders exist implicitly."""

    def __init__(self, files: dict[Path, bytes] | None = None) -> None:
        self.files: dict[Path, bytes] = dict(files or {})
        self.ages: dict[Path, float] = {}
        """What `age` reports per file; a file not in it is an hour old."""

    def read(self, path: Path) -> bytes | None:
        return self.files.get(path)

    def write(self, path: Path, data: bytes, tag: str) -> None:
        del tag
        self.files[path] = bytes(data)

    def append(self, path: Path, data: bytes) -> None:
        self.files[path] = self.files.get(path, b"") + data

    def create(self, path: Path, data: bytes) -> None:
        if path in self.files:
            raise FileExistsError(str(path))
        self.files[path] = bytes(data)

    def delete(self, path: Path) -> None:
        self.files.pop(path, None)

    def link(self, source: Path, target: Path) -> None:
        if source not in self.files:
            raise FileNotFoundError(str(source))
        self.files[target] = self.files[source]

    def move(self, source: Path, target: Path) -> None:
        if source not in self.files:
            raise FileNotFoundError(str(source))
        self.files[target] = self.files.pop(source)

    def names(self, folder: Path) -> list[str]:
        return sorted(
            {
                p.relative_to(folder).parts[0]
                for p in self.files
                if p.is_relative_to(folder)
            }
        )

    def age(self, path: Path) -> float | None:
        return self.ages.get(path, 3600.0) if path in self.files else None

    def remove_tree(self, folder: Path) -> None:
        for path in [p for p in self.files if p.is_relative_to(folder)]:
            del self.files[path]


class FailingStore:
    """Wraps a store and fails its `fail_at`-th operation (counted from 1), or each of a
    set of them, with `error`;
    `count` tells how many operations ran, so a test can first count a run, then fail every
    step of it in turn. With `only`, only operations of that name (`write`, `append`, ...)
    are counted. An `error` that is no `Exception` stands for a crash: the pipeline neither
    catches nor rolls it back. With `dies`, every operation after the first failure fails as
    well, as nothing runs after a crash: no clean-up, no lock removed. With `torn`, a failing
    `append` first writes half its bytes, as a crash in the middle of a journal line would,
    and a failing `write` leaves its temporary file with half the bytes."""

    def __init__(
        self,
        inner: Store,
        fail_at: int | Collection[int] | None = None,
        only: str | None = None,
        *,
        error: type[BaseException] = OSError,
        torn: bool = False,
        dies: bool = False,
    ) -> None:
        self.inner = inner
        self.fail_at = {fail_at} if isinstance(fail_at, int) else set(fail_at or ())
        self.only = only
        self.error = error
        self.torn = torn
        self.dies = dies
        self.dead = False
        self.injected = False
        """Whether the last failure was an injected one, not one after it (`dies`)."""
        self.count = 0

    def _failing(self, name: str) -> bool:
        if self.dead:
            self.injected = False
            return True
        if self.only is not None and name != self.only:
            return False
        self.count += 1
        failing = self.count in self.fail_at
        self.dead = failing and self.dies
        self.injected = failing
        return failing

    def _step(self, name: str, path: Path) -> None:
        if self._failing(name):
            self._raise(name, path)

    def _raise(self, name: str, path: Path) -> None:
        raise self.error(f"injected failure at operation {self.count} ({name} {path})")

    def read(self, path: Path) -> bytes | None:
        self._step("read", path)
        return self.inner.read(path)

    def write(self, path: Path, data: bytes, tag: str) -> None:
        if self._failing("write"):
            if self.torn and self.injected:
                self.inner.write(
                    temporary_path(path, tag), data[: len(data) // 2], "torn"
                )
            self._raise("write", path)
        self.inner.write(path, data, tag)

    def append(self, path: Path, data: bytes) -> None:
        if self._failing("append"):
            if self.torn and self.injected:
                self.inner.append(path, data[: len(data) // 2])
            self._raise("append", path)
        self.inner.append(path, data)

    def create(self, path: Path, data: bytes) -> None:
        self._step("create", path)
        self.inner.create(path, data)

    def delete(self, path: Path) -> None:
        self._step("delete", path)
        self.inner.delete(path)

    def link(self, source: Path, target: Path) -> None:
        self._step("link", source)
        self.inner.link(source, target)

    def move(self, source: Path, target: Path) -> None:
        self._step("move", source)
        self.inner.move(source, target)

    def names(self, folder: Path) -> list[str]:
        self._step("names", folder)
        return self.inner.names(folder)

    def age(self, path: Path) -> float | None:
        self._step("age", path)
        return self.inner.age(path)

    def remove_tree(self, folder: Path) -> None:
        self._step("remove_tree", folder)
        self.inner.remove_tree(folder)
