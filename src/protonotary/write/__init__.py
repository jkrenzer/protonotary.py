"""The one path that writes into the project tree (0.1.0:D0023).

Nothing else in protonotary writes a file the build owns: every change goes through
`Pipeline.apply` as a journalled transaction (0.1.0:D0046, 0.1.0:S0012). The file operations
themselves live in `store`, the journal format in `journal`. The one other file protonotary
writes is the short-lived copy a document is linted in (`lint_copy`).
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from ..errors import WriteFailed
from ..paths import confine
from .pipeline import ChangeSet, Operation, Pipeline
from .proposals import Proposal, Proposals
from .store import DiskStore, FailingStore, MemoryStore, Store


def lint_copy_path(document: Path) -> Path:
    """The hidden temporary file a document is linted in, beside it:
    `.<name>.protonotary-lint<suffix>`, so the linter still sees the suffix."""
    return document.with_name(f".{document.stem}.protonotary-lint{document.suffix}")


@contextmanager
def lint_copy(
    root: Path, document: Path, content: bytes, *, avoid: Path | None = None
) -> Iterator[Path]:
    """`content` in a hidden temporary file beside `document` (`lint_copy_path`), so a
    linter's location-based configuration applies as to the document itself (0.1.0:R0018).

    The file is created exclusively and confined to `root` (and out of `avoid`, the state
    tree) like every project path (0.1.0:D0051); it is removed on exit, also on failure.
    Missing folders are created and removed again if they are still empty. An existing file
    of that name is left alone: exit 6 naming it."""
    path = confine(root, lint_copy_path(document), absolute=True, avoid=avoid)
    created: list[Path] = []
    folder = path.parent
    while not folder.exists():
        created.append(folder)
        folder = folder.parent
    owned = False
    try:
        try:
            for folder in reversed(created):
                try:
                    folder.mkdir()
                except FileExistsError:  # made meanwhile by someone else: not ours
                    created.remove(folder)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            handle = os.open(path, flags, 0o644)
            owned = True
            with os.fdopen(handle, "wb") as stream:
                stream.write(content)
        except FileExistsError as exc:
            raise WriteFailed(
                f"{path} exists; remove it if no other lint of this document is running"
            ) from exc
        except OSError as exc:
            raise WriteFailed(f"{path}: {exc.strerror or exc}") from exc
        yield path
    finally:
        if owned:
            path.unlink(missing_ok=True)
        for folder in created:
            try:
                folder.rmdir()
            except OSError:  # not empty: someone else put a file there meanwhile
                break


__all__ = [
    "ChangeSet",
    "DiskStore",
    "FailingStore",
    "MemoryStore",
    "Operation",
    "Pipeline",
    "Proposal",
    "Proposals",
    "Store",
    "lint_copy",
    "lint_copy_path",
]
