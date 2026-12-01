"""The files a project load reads, recorded where they are read.

Every place that opens a file while protonotary loads a project or plans a build calls
`note_read`: YAML files (data, kind data, provider manifests), Python files loaded by path or
fingerprinted by their source, templates, and the folders digested as a whole. A `Project`
collects them while `recording_reads` is active, so the build can refuse to write its lock or
snapshot over any of them (0.1.0:D0052) from one source of truth instead of a list of kinds of
input that could miss one.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

_READS: ContextVar[set[Path] | None] = ContextVar("protonotary_reads", default=None)


def note_read(path: Any) -> None:
    """Record that `path` was read, if a recording is active. Anything that is not a file
    system path (a package resource in a zip, say) is ignored: it cannot be an output.
    """
    reads = _READS.get()
    if reads is not None and isinstance(path, (str, Path)):
        reads.add(Path(path).resolve())


@contextmanager
def recording_reads(reads: set[Path]) -> Iterator[set[Path]]:
    """Record every `note_read` into `reads` while the context is active."""
    token = _READS.set(reads)
    try:
        yield reads
    finally:
        _READS.reset(token)
