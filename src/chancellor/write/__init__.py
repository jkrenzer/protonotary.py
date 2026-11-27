"""The one path that writes into the project tree (0.1.0:D0023).

Nothing else in chancellor writes a file the build owns: every change goes through
`Pipeline.apply` as a journalled transaction (0.1.0:D0046, 0.1.0:S0012). The file operations
themselves live in `store`, the journal format in `journal`.
"""

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .pipeline import ChangeSet, Operation, Pipeline
from .store import DiskStore, FailingStore, MemoryStore, Store


@contextmanager
def scratch_file(name: str, content: bytes) -> Iterator[Path]:
    """`content` in a temporary file called `name`, outside the project tree and removed on
    exit: for tools that only read files, such as the linter under `render --lint`."""
    with tempfile.TemporaryDirectory(prefix="chancellor-") as folder:
        path = Path(folder) / name
        path.write_bytes(content)
        yield path


__all__ = [
    "ChangeSet",
    "DiskStore",
    "FailingStore",
    "MemoryStore",
    "Operation",
    "Pipeline",
    "Store",
    "scratch_file",
]
