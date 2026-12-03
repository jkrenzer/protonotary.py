"""Locating the project and building paths inside it.

The project root is found by a hierarchy (0.1.0:D0061, 0.1.0:D0062): a root named with `--root`
or `$PROTONOTARY_ROOT` wins; otherwise the preference `root_discovery` decides: `data-file`, the
default, takes the data file's own folder; `repository` the nearest folder upwards holding a
`pyproject.toml` or a `.git`, else the data file's folder. Protonotary's own location never takes
part. Every configured path resolves against the root, must stay inside it — symlinks included —
and is stored repo-relative in POSIX form.

`output_path_for` is the only place a document's output path is constructed. Paths are never
parsed back into records.
"""

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .api import Model
from .errors import ConfigError

DATA_FILE = "protonotary.yaml"
"""Name of the data file found by walking up from the working directory."""

DATA_FILE_ENV = "PROTONOTARY_DATA"

ROOT_ENV = "PROTONOTARY_ROOT"
"""Names the project root directly, below `--root` (0.1.0:D0062)."""

ROOT_DISCOVERY_ENV = "PROTONOTARY_ROOT_DISCOVERY"
"""The root preference, below `--root-discovery` and above the configuration (0.1.0:D0062)."""

ROOT_DISCOVERY = ("data-file", "repository")
"""Values of `root_discovery`, the default first (0.1.0:D0062)."""

ROOT_MARKERS = ("pyproject.toml", DATA_FILE, ".git")
"""Files that find the project: the root markers and the data file. `.git` is a file in a
worktree or a submodule."""


def find_data_file(
    explicit: Path | None = None,
    start: Path | None = None,
    *,
    within: Path | None = None,
) -> Path | None:
    """The data file: `explicit`, else `$PROTONOTARY_DATA`, else the nearest `protonotary.yaml`.

    With `within`, a named root, the search starts at `start` (the working directory) only when
    that lies inside the root, else at the root, and never goes above it; a data file outside the
    root exits 1 (0.1.0:D0062)."""
    if explicit is None and os.environ.get(DATA_FILE_ENV):
        explicit = Path(os.environ[DATA_FILE_ENV])
    if explicit is not None:
        if not explicit.is_file():
            raise ConfigError(f"Data file not found: {explicit}")
        found = explicit.resolve()
        if within is not None and not found.is_relative_to(within):
            raise ConfigError(
                f"Data file {found} lies outside the named project root {within}"
            )
        return found
    folder = (start or Path.cwd()).resolve()
    if within is not None and not folder.is_relative_to(within):
        folder = within
    for candidate in (folder, *folder.parents):
        if (candidate / DATA_FILE).is_file():
            return candidate / DATA_FILE
        if candidate == within:
            break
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


@dataclass(frozen=True)
class RootOptions:
    """What the run says about the root: `--root` and `--root-discovery`. Left out, each falls
    back to its environment variable (0.1.0:D0062)."""

    root: Path | None = None
    discovery: str | None = None


@dataclass(frozen=True)
class Location:
    """The data file and the project root, and the rule that found the root."""

    data_file: Path | None
    root: Path
    rule: str
    """`--root`, `$PROTONOTARY_ROOT`, a `root_discovery` value, or `working directory` when
    there is no data file and no named root."""
    source: str = ""
    """Where a `root_discovery` value came from: option, environment, configuration or
    default."""
    options: RootOptions = RootOptions()
    """The run's `--root` and `--root-discovery`, for loading the project again."""

    def describe(self) -> str:
        """The root and the rule that found it, as `doctor` and `-v` print it."""
        if self.rule in ROOT_DISCOVERY:
            how = f"root_discovery {self.rule} ({self.source})"
        else:
            how = self.rule
        return f"project root: {self.root}, found by {how}"

    def repository_above(self) -> Path | None:
        """Under `data-file`: the folder `repository` would take as the root when it lies above
        this root, else `None`."""
        if self.rule != "data-file" or self.data_file is None:
            return None
        folder = find_root(self.data_file)
        return folder if folder != self.root else None

    def notes(self) -> list[str]:
        """The root line and, under `data-file`, the note on the folder above that
        `repository` would take; `doctor` reports them as notes and `-v` logs them
        (0.1.0:D0062)."""
        lines = [self.describe()]
        above = self.repository_above()
        if above is not None:
            marker = "pyproject.toml" if (above / "pyproject.toml").exists() else ".git"
            lines.append(
                f"{above} above the project root holds {marker}; root_discovery "
                "repository would make it the root"
            )
        return lines


def _named_root(options: RootOptions) -> tuple[Path, str] | None:
    """The root named by `--root`, else `$PROTONOTARY_ROOT`, resolved; it must be a folder."""
    if options.root is not None:
        named, rule = options.root, "--root"
    elif os.environ.get(ROOT_ENV):
        named, rule = Path(os.environ[ROOT_ENV]), f"${ROOT_ENV}"
    else:
        return None
    if not named.is_dir():
        raise ConfigError(f"{rule}: {named} is not an existing folder")
    return named.resolve(), rule


def check_root_discovery(value: Any, setting: str) -> str:
    """`value` when it is a `root_discovery` value, else exit 1 naming `setting`."""
    if value not in ROOT_DISCOVERY:
        raise ConfigError(
            f"{setting}: unknown root discovery {value!r}; expected "
            f"{' or '.join(ROOT_DISCOVERY)}"
        )
    return str(value)


def locate(
    explicit: Path | None = None,
    options: RootOptions | None = None,
    *,
    start: Path | None = None,
    configured: Callable[[Path], tuple[str, Any]] | None = None,
) -> Location:
    """Find the data file and the project root by the hierarchy (0.1.0:D0061, 0.1.0:D0062).

    A named root wins. Otherwise `root_discovery` comes from `--root-discovery`, else
    `$PROTONOTARY_ROOT_DISCOVERY`, else `configured(data_file)` (the setting's name and its
    value in the main data file, `None` when unset), else the default `data-file`. Without a
    data file the root is the named root, else the working directory (`start`). An unknown
    preference value exits 1 also when a named root makes it moot."""
    options = options or RootOptions()
    value: Any = None
    source = ""
    if options.discovery is not None:
        source = "option"
        value = check_root_discovery(options.discovery, "--root-discovery")
    elif os.environ.get(ROOT_DISCOVERY_ENV):
        source = "environment"
        value = check_root_discovery(
            os.environ[ROOT_DISCOVERY_ENV], f"${ROOT_DISCOVERY_ENV}"
        )
    named = _named_root(options)
    if named is not None:
        root, rule = named
        return Location(
            find_data_file(explicit, start, within=root), root, rule, options=options
        )
    found = find_data_file(explicit, start)
    if found is None:
        return Location(
            None, (start or Path.cwd()).resolve(), "working directory", options=options
        )
    if value is None:
        setting, value = configured(found) if configured else ("", None)
        source = "configuration" if value is not None else "default"
        value = check_root_discovery(
            ROOT_DISCOVERY[0] if value is None else value, setting
        )
    root = found.resolve().parent if value == "data-file" else find_root(found)
    return Location(found, root, value, source, options)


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
