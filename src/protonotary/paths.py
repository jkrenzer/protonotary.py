"""Locating the project and building paths inside it.

The project root is found by walking up from the data file: the nearest folder holding a
`pyproject.toml` or a `.git`, else the data file's own folder. Protonotary's
own location never takes part. Every configured path resolves against the root, must stay
inside it — symlinks included — and is stored repo-relative in POSIX form.

`output_path_for` is the only place a document's output path is constructed. Paths are never
parsed back into records.
"""

import os
from pathlib import Path, PurePosixPath

from .api import Model
from .errors import ConfigError

DATA_FILE = "protonotary.yaml"
"""Name of the data file found by walking up from the working directory."""

DATA_FILE_ENV = "PROTONOTARY_DATA"

ROOT_MARKERS = ("pyproject.toml", DATA_FILE, ".git")
"""Files that find the project: the root markers and the data file. `.git` is a file in a
worktree or a submodule."""


def find_data_file(
    explicit: Path | None = None, start: Path | None = None
) -> Path | None:
    """The data file: `explicit`, else `$PROTONOTARY_DATA`, else the nearest `protonotary.yaml`."""
    if explicit is None and os.environ.get(DATA_FILE_ENV):
        explicit = Path(os.environ[DATA_FILE_ENV])
    if explicit is not None:
        if not explicit.is_file():
            raise ConfigError(f"Data file not found: {explicit}")
        return explicit.resolve()
    folder = (start or Path.cwd()).resolve()
    for candidate in (folder, *folder.parents):
        if (candidate / DATA_FILE).is_file():
            return candidate / DATA_FILE
    return None


def find_root(data_file: Path) -> Path:
    """Project root for a data file: the nearest folder upwards holding a `pyproject.toml` or a
    `.git`, else the data file's own folder. Nearest wins, so a `pyproject.toml` above the
    repository never takes the root out of it."""
    start = data_file.resolve().parent
    for folder in (start, *start.parents):
        if (folder / "pyproject.toml").exists() or (folder / ".git").exists():
            return folder
    return start


def confine(
    root: Path,
    path: str | PurePosixPath | Path,
    *,
    setting: str = "path",
    absolute: bool = False,
    avoid: Path | None = None,
    scope: str = "the project root",
) -> Path:
    """The one check that a path stays in scope: resolve `path` against `root` (symlinks
    followed, `..` collapsed), then require the result below `root`, else exit 1. A
    configured path must be relative; with `absolute`, an absolute path below `root` is
    taken too (CLI arguments, write targets). With `avoid`, a path that resolves into that
    folder (the state tree) is refused as well. `scope` names `root` in the error."""
    candidate = Path(path)
    if candidate.is_absolute() and not absolute:
        raise ConfigError(f"{setting}: {path} must be relative to {scope}")
    base = root.resolve()
    resolved = (base / candidate).resolve()
    if not resolved.is_relative_to(base):
        raise ConfigError(
            f"{setting}: {path} resolves to {resolved}, outside {scope} {root}"
        )
    if avoid is not None and resolved.is_relative_to(avoid.resolve()):
        raise ConfigError(f"{setting}: {path} lies in the state tree {avoid}")
    return resolved


def inside(root: Path, path: Path) -> Path | None:
    """`path` resolved when it stays below `root`, else `None`: for files a scan finds,
    which are skipped, not refused, when a symlink leads out."""
    try:
        return confine(root, path, absolute=True)
    except ConfigError:
        return None


def relative(root: Path, path: Path) -> str:
    """`path` relative to `root`, in POSIX form."""
    return PurePosixPath(path.resolve().relative_to(root.resolve())).as_posix()


def template_suffix(template: str) -> str:
    """Output suffix of a template name: `decision.md.j2` gives `.md`."""
    name = PurePosixPath(template).name.removesuffix(".j2")
    return PurePosixPath(name).suffix


MAX_NAME_BYTES = 255
"""Longest file or folder name, in UTF-8 bytes, that common file systems take."""

MAX_PATH_CHARS = 240
"""Longest document path relative to the project root: Windows' 260-character limit, less
room for the folder the project is checked out to."""

WINDOWS_RESERVED = frozenset(
    ["CON", "PRN", "AUX", "NUL"]
    + [f"{device}{n}" for device in ("COM", "LPT") for n in range(1, 10)]
)
"""Device names Windows reserves, with any extension (`CON.md` too)."""

WINDOWS_INVALID = frozenset('<>:"|?*\\') | frozenset(chr(c) for c in range(32))
"""Characters Windows refuses in a file name; `/` separates names everywhere."""


def portable_path_problem(rel: str) -> str | None:
    """Why the relative POSIX path `rel` cannot be a file on every platform, or `None`:
    a name that Windows refuses (a reserved device name, an invalid character, a trailing
    space or dot), a name longer than 255 bytes, or a path longer than 240 characters.
    """
    if len(rel) > MAX_PATH_CHARS:
        return f"the path is {len(rel)} characters long, more than {MAX_PATH_CHARS}"
    for name in rel.split("/"):
        if len(name.encode("utf-8")) > MAX_NAME_BYTES:
            return f"the name {name!r} is longer than {MAX_NAME_BYTES} bytes"
        invalid = sorted(set(name) & WINDOWS_INVALID)
        if invalid:
            shown = ", ".join(repr(c) for c in invalid)
            return f"the name {name!r} contains {shown}, which Windows does not allow"
        if name.split(".", 1)[0].rstrip(" ").upper() in WINDOWS_RESERVED:
            return f"the name {name!r} is a device name Windows reserves"
        if name != name.rstrip(" ."):
            return f"the name {name!r} ends in a space or a dot, which Windows drops"
    return None


def output_path_for(root: Path, folder: str, record: Model, template: str) -> Path:
    """The output path of a record's document; the only place one is built. The file name
    must be one name, and the path must work on every platform (`portable_path_problem`).
    """
    confine(root, folder, setting="folder")
    setting = f"document of {record.id}"
    name = record.output_name(template_suffix(template))
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise ConfigError(
            f"{setting}: file name {name!r} must be a single name, without / or \\; "
            "check the record's ID"
        )
    path = confine(root, PurePosixPath(folder) / name, setting=setting)
    rel = relative(root, path)
    problem = portable_path_problem(rel)
    if problem is not None:
        raise ConfigError(
            f"{setting}: {rel} cannot be written on every platform: {problem}. Shorten or "
            "change the record's ID or title (or its short_title, if its kind has one), or "
            "the kind's folder"
        )
    return path
