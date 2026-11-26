"""The one function that writes into the project tree.

Nothing else in chancellor writes a file the build owns. Step 7 of the release plan replaces
the body with propose and apply (staging inside the repository, backups, journal, recover);
callers keep calling `apply`.
"""

import tempfile
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path


def apply(writes: Mapping[Path, bytes], deletes: Iterable[Path] = ()) -> None:
    """Write files (creating folders) and delete files, in that order."""
    for path, content in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    for path in deletes:
        path.unlink(missing_ok=True)


@contextmanager
def scratch_file(name: str, content: bytes) -> Iterator[Path]:
    """`content` in a temporary file called `name`, outside the project tree and removed on
    exit: for tools that only read files, such as the linter under `render --lint`."""
    with tempfile.TemporaryDirectory(prefix="chancellor-") as folder:
        path = Path(folder) / name
        path.write_bytes(content)
        yield path
