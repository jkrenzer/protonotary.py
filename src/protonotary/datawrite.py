"""Writing one record back into the data (0.1.0:S0002, "Writing data"; 0.1.0:S0012, "Data
write-back").

A changed record goes back to the file it came from; a new one to its kind's `data` file when
one is set, else to the main data file. The file is edited through a YAML round trip, so
comments, key order and quoting stay where the round trip can keep them: values that did not
change keep their nodes, a changed value is replaced in place, a new record is inserted in ID
order with its fields in model order. The record's data is what its model's `model_save` hook
returns. A file with CRLF line endings is written with CRLF.

Nothing here writes a file: the result is the file's new bytes, which a proposal stages and the
write pipeline applies.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any, Literal

from pydantic_core import to_jsonable_python
from ruamel.yaml import YAML, YAMLError
from ruamel.yaml.comments import CommentedMap, CommentedSeq

from .api import Model
from .errors import ConfigError, InputError, not_utf8
from .paths import confine, relative
from .project import Project
from .yamlio import block_styled

Indent = tuple[int, int, int]
"""ruamel's `mapping`, `sequence` and `offset` indentation."""

DEFAULT_INDENT: Indent = (2, 4, 2)
"""protonotary's own style, as `yamlio` writes YAML: sequences indented under their key."""

CANDIDATE_INDENTS: tuple[Indent, ...] = (
    DEFAULT_INDENT,
    (2, 2, 0),
    (4, 4, 2),
    (4, 4, 0),
    (4, 6, 4),
    (2, 3, 1),
)
"""Indentations tried on a file, in order; the first whose round trip gives the file back
unchanged is the file's own."""


@dataclass(frozen=True)
class DataEdit:
    """A data file's bytes before and after one record's write-back."""

    path: Path
    """The data file, absolute."""
    rel: str
    """The data file, relative to the project root."""
    before: bytes | None
    """Its bytes now; `None` when it does not exist yet."""
    after: bytes
    reformatted: bool = False
    """Whether the round trip could not keep the file's form: it changes beyond the record."""

    @property
    def changed(self) -> bool:
        return self.before != self.after


def _yaml(indent: Indent) -> YAML:
    yaml = YAML(typ="rt", pure=True)
    yaml.preserve_quotes = True
    yaml.default_flow_style = False
    yaml.allow_unicode = True
    yaml.width = 4096  # never re-wrap: block scalars keep their own folds
    yaml.indent(mapping=indent[0], sequence=indent[1], offset=indent[2])
    return yaml


def _dump(yaml: YAML, data: Any) -> str:
    stream = StringIO()
    yaml.dump(data, stream)
    return stream.getvalue()


@dataclass
class _Document:
    """A data file read for a round trip."""

    data: Any
    indent: Indent
    crlf: bool
    exact: bool
    """Whether the round trip of the unchanged data gives the file back byte for byte."""


def _read(path: Path, rel: str, before: bytes | None) -> _Document:
    if before is None:
        return _Document(CommentedMap(), DEFAULT_INDENT, crlf=False, exact=True)
    try:
        raw = before.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError(not_utf8(path, exc)) from exc
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    first: _Document | None = None
    for indent in CANDIDATE_INDENTS:
        yaml = _yaml(indent)
        try:
            data = yaml.load(text)
        except YAMLError as exc:
            raise InputError(f"{rel}: invalid YAML: {exc}") from exc
        if data is None:
            data = CommentedMap()
        exact = _dump(yaml, data) == text if text.strip() else True
        found = _Document(data, indent, crlf=crlf, exact=exact)
        if exact:
            return found
        first = first or found
    assert first is not None
    return first


def _write(document: _Document) -> bytes:
    text = _dump(_yaml(document.indent), document.data)
    if document.crlf:
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8")


def _same(old: Any, new: Any) -> bool:
    """Whether a node read from YAML holds the value `model_save` gave, compared as JSON
    data (a YAML date equals its ISO string)."""
    try:
        return bool(to_jsonable_python(old) == to_jsonable_python(new))
    except Exception:  # pylint: disable=broad-exception-caught
        return False


class _Writer:
    """Merges new values into round-trip nodes, keeping the nodes of equal values."""

    def __init__(self, indent: Indent, width: int) -> None:
        self.mapping = indent[0]
        self.sequence = indent[1]
        self.width = width

    def styled(self, value: Any, column: int) -> Any:
        return block_styled(value, column, self.width)

    def merge(self, old: Any, new: Any, column: int) -> Any:
        """`old` updated to hold `new`, in place where both are mappings or both lists, so
        the comments and styles of what did not change stay; keys go in `new`'s order where
        they are added."""
        if _same(old, new):
            return old
        if isinstance(old, CommentedMap) and isinstance(new, dict):
            for key in [k for k in old if k not in new]:
                del old[key]
            position = 0
            for key, value in new.items():
                if key in old:
                    old[key] = self.merge(old[key], value, column + self.mapping)
                    position = list(old).index(key) + 1
                else:
                    old.insert(position, key, self.styled(value, column + self.mapping))
                    position += 1
            return old
        if isinstance(old, CommentedSeq) and isinstance(new, list):
            for index, value in enumerate(new):
                if index < len(old):
                    old[index] = self.merge(old[index], value, column + self.sequence)
                else:
                    old.append(self.styled(value, column + self.sequence))
            keep = len(new)
            del old[keep:]
            return old
        return self.styled(new, column)


def _section(document: _Document, kind: str, whole: bool) -> CommentedMap:
    """The kind's section in the file: the whole file for a kind's own data file, else its
    top-level key, created when missing."""
    if not isinstance(document.data, CommentedMap):
        raise InputError("the data file must hold a mapping")
    if whole:
        return document.data
    section = document.data.get(kind)
    if section is None:
        section = CommentedMap()
        document.data[kind] = section
    if not isinstance(section, CommentedMap):
        raise InputError(f"{kind} must be a mapping with core and records")
    return section


def _records(section: CommentedMap) -> CommentedSeq:
    records = section.get("records")
    if records is None:
        records = CommentedSeq()
        section["records"] = records
    if not isinstance(records, CommentedSeq):
        raise InputError("records must be a list")
    return records


def _ids(records: CommentedSeq) -> Iterator[tuple[int, Any]]:
    for index, item in enumerate(records):
        yield index, item.get("id") if isinstance(item, dict) else None


def _file_for(project: Project, kind: str, origin: str | None) -> tuple[str, bool]:
    """The data file, relative to the root, a record of `kind` is written to, and whether it
    is the kind's own data file (holding only the kind's section)."""
    tree = project.tree
    if tree is None or project.data_file is None:
        raise ConfigError(
            "writing a record needs a data file: create protonotary.yaml or pass --data"
        )
    if origin is None:
        own = [name for name, owner in tree.kind_files.items() if owner == kind]
        origin = own[0] if own else relative(project.root, project.data_file)
    return origin, origin in tree.kind_files


def _open(project: Project, rel: str) -> tuple[Path, bytes | None, _Document]:
    path = confine(project.root, rel, setting="data file", absolute=True)
    before = path.read_bytes() if path.is_file() else None
    return path, before, _read(path, rel, before)


def _origin(project: Project, kind: str, part: str, record: Model) -> str | None:
    """The file the record, or the kind's core, comes from; `None` for a new one."""
    tree = project.tree
    if tree is None:
        return None
    if part == "core_document":
        section = project.sections.get(kind)
        current = section.core if section is not None else None
        return tree.record_origins.get((kind, current.id)) if current else None
    return tree.record_origins.get((kind, record.id))


def _put(
    section: CommentedMap, part: str, saved: Any, writer: "_Writer", column: int
) -> Literal["added", "replaced"]:
    """Insert or replace `saved` in `section`: as its core, or in its records by ID; keys
    of the section start at `column`."""
    if part == "core_document":
        if "core" in section:
            section["core"] = writer.merge(
                section["core"], saved, column + writer.mapping
            )
            return "replaced"
        section.insert(0, "core", writer.styled(saved, column + writer.mapping))
        return "added"
    records = _records(section)
    record_id = saved.get("id")
    item_column = column + writer.sequence
    found = [i for i, rid in _ids(records) if rid == record_id]
    if found:
        records[found[0]] = writer.merge(records[found[0]], saved, item_column)
        return "replaced"
    later = [i for i, rid in _ids(records) if str(rid) > str(record_id)]
    records.insert(
        later[0] if later else len(records), writer.styled(saved, item_column)
    )
    return "added"


def write_record(
    project: Project, kind: str, part: str, record: Model
) -> tuple[DataEdit, Literal["added", "replaced"]]:
    """The data file holding `record` (validated, of `kind`) after inserting or replacing it;
    `part` is `records` or `core_document`, which replaces the kind's core."""
    rel, whole = _file_for(project, kind, _origin(project, kind, part, record))
    path, before, document = _open(project, rel)
    writer = _Writer(document.indent, project.config.wrap_width)
    try:
        section = _section(document, kind, whole)
        saved = record.model_save()
        if part != "core_document":
            saved["id"] = record.id  # the key `_put` finds it by, always written
        action = _put(section, part, saved, writer, 0 if whole else writer.mapping)
    except InputError as exc:
        raise InputError(f"{rel}: {exc}") from exc
    edit = DataEdit(path, rel, before, _write(document), not document.exact)
    return edit, action


def delete_record(project: Project, record_id: str) -> tuple[DataEdit, str]:
    """The data file of the record `record_id` after removing it, and the record's kind. A
    core document cannot be removed."""
    found = project.records.get(record_id)
    if found is None:
        raise ConfigError(f"Unknown record ID: {record_id}")
    kind, record = found
    section = project.sections.get(kind)
    if section is not None and section.core is record:
        raise ConfigError(
            f"{record_id} is the core document of {kind}; a core document cannot be deleted"
        )
    origin = (
        project.tree.record_origins.get((kind, record_id)) if project.tree else None
    )
    if origin is None:
        raise ConfigError(f"{record_id}: no data file holds it")
    rel, whole = _file_for(project, kind, origin)
    path, before, document = _open(project, rel)
    try:
        records = _records(_section(document, kind, whole))
    except InputError as exc:
        raise InputError(f"{rel}: {exc}") from exc
    for index, rid in _ids(records):
        if rid == record_id:
            del records[index]
            break
    else:
        raise ConfigError(f"{record_id}: not found in {rel}")
    return DataEdit(path, rel, before, _write(document), not document.exact), kind
