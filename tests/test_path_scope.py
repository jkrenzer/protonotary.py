"""Paths stay in scope: every path from configuration, data, the lock, the journal, CLI
arguments or a provider is resolved and must stay below its root (`paths.confine`). Each input
kind is tried with `..`, an absolute path and a symlink that leads out."""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from chancellor.canonical import digest
from chancellor.codeload import load_object
from chancellor.errors import ConfigError, ExitCode
from chancellor.paths import confine, inside, output_path_for
from chancellor.write import ChangeSet, MemoryStore, Pipeline
from chancellor.write.recover import recover

from .conftest import edit
from .test_providers import add_provider

symlinks = pytest.mark.skipif(
    os.name == "nt", reason="symlinks need privileges on Windows"
)

ESCAPES = ["dotdot", "absolute", "symlink"]


@pytest.fixture(name="outside")
def outside_folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder outside the project, with a file `out.yaml` in it."""
    folder = tmp_path_factory.mktemp("outside")
    (folder / "out.yaml").write_text("{}\n", encoding="utf-8")
    return folder


def escape(
    project_dir: Path, outside: Path, how: str, name: str, *, folder: bool
) -> str:
    """A path that leads from the project to `outside` (or its `out.yaml`), as `how` says;
    a symlink is created in the project as `name`."""
    target = outside if folder else outside / "out.yaml"
    if how == "dotdot":
        return os.path.relpath(target, project_dir)
    if how == "absolute":
        return str(target)
    if os.name == "nt":
        pytest.skip("symlinks need privileges on Windows")
    link = project_dir / name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target, target_is_directory=folder)
    return name


def set_config(project_dir: Path, **values: Any) -> None:
    edit(
        project_dir / "chancellor.yaml",
        lambda d: d["config"]["chancellor"].update(values),
    )


# The helper


@symlinks
def test_confine_resolves_before_it_compares(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "out").symlink_to(tmp_path)
    assert confine(root, "sub/../x") == root.resolve() / "x"
    for path in ("../x", "sub/../../x", "out/x"):
        with pytest.raises(ConfigError, match="outside the project root"):
            confine(root, path, setting="s")
    with pytest.raises(ConfigError, match="must be relative"):
        confine(root, str(root / "x"))
    assert confine(root, root / "x", absolute=True) == root.resolve() / "x"
    with pytest.raises(ConfigError, match="outside the project root"):
        confine(root, tmp_path / "x", absolute=True)
    with pytest.raises(ConfigError, match="lies in the state tree"):
        confine(root, "sub/../state/x", avoid=root / "state")
    assert inside(root, root / "out" / "x") is None
    assert inside(root, root / "sub" / "x") == root.resolve() / "sub/x"


# Configured paths


@pytest.mark.parametrize("how", ESCAPES)
@pytest.mark.parametrize(
    ("values", "folder"),
    [
        (lambda p: {"kinds": {"decisions": {"folder": p}}}, True),
        (lambda p: {"kinds": {"decisions": {"data": p}}}, False),
        (lambda p: {"include": [p]}, False),
        (lambda p: {"lock": p}, False),
        (lambda p: {"snapshot": p}, False),
        (lambda p: {"state": p}, True),
        (lambda p: {"providers": [{"name": "extprov", "path": p}]}, True),
    ],
    ids=["folder", "data", "include", "lock", "snapshot", "state", "provider"],
)
def test_configured_path_cannot_leave_the_root(
    project_dir: Path, cli, outside: Path, how: str, values: Any, folder: bool
) -> None:
    path = escape(project_dir, outside, how, "link", folder=folder)
    set_config(project_dir, **values(path))
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG, err
    assert "outside the project root" in err or "must be relative" in err, err
    assert sorted(p.name for p in outside.iterdir()) == ["out.yaml"]


@symlinks
def test_include_folder_entry_cannot_lead_out(
    project_dir: Path, cli, outside: Path
) -> None:
    (project_dir / "more").mkdir()
    (project_dir / "more" / "a.yaml").symlink_to(outside / "out.yaml")
    set_config(project_dir, include=["more"])
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and "outside the project root" in err, err


@pytest.mark.parametrize("how", ["dotdot", "absolute"])
def test_code_reference_cannot_leave_the_root(
    project_dir: Path, outside: Path, how: str
) -> None:
    (outside / "mod.py").write_text("X = 1\n", encoding="utf-8")
    path = escape(project_dir, outside, how, "", folder=True) + "/mod.py"
    with pytest.raises(ConfigError, match="outside the project root|must be relative"):
        load_object(project_dir, f"{path}:X", "setting")


@symlinks
def test_code_reference_symlink_cannot_lead_out(
    project_dir: Path, outside: Path
) -> None:
    (outside / "mod.py").write_text("X = 1\n", encoding="utf-8")
    (project_dir / "mod.py").symlink_to(outside / "mod.py")
    with pytest.raises(ConfigError, match="outside the project root"):
        load_object(project_dir, "mod.py:X", "setting")


# Documents a record names


class Escaping:
    """A record whose document name leads out of its folder."""

    id = "D0001"

    def __init__(self, name: str) -> None:
        self.name = name

    def output_name(self, suffix: str) -> str:
        del suffix
        return self.name


@pytest.mark.parametrize("name", ["../../../x.md", "/tmp/x.md"])
def test_document_name_cannot_leave_the_root(tmp_path: Path, name: str) -> None:
    with pytest.raises(ConfigError, match="outside the project root|must be relative"):
        output_path_for(
            tmp_path, "arch/decisions", Escaping(name), "d.md.j2"
        )  # type: ignore[arg-type]


@symlinks
def test_document_symlink_cannot_lead_out(
    project_dir: Path, cli, outside: Path
) -> None:
    assert cli("build")[0] == ExitCode.SUCCESS
    [document] = sorted((project_dir / "arch/decisions").glob("D0001*.md"))
    document.unlink()
    document.symlink_to(outside / "out.yaml")
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and "outside the project root" in err, err
    assert (outside / "out.yaml").read_text("utf-8") == "{}\n"


@symlinks
def test_untracked_scan_skips_a_symlink_that_leads_out(
    project_dir: Path, cli, outside: Path
) -> None:
    assert cli("build")[0] == ExitCode.SUCCESS
    (project_dir / "arch/decisions/D0999-stray.md").symlink_to(outside / "out.yaml")
    code, out, err = cli("build")
    assert code == ExitCode.SUCCESS and "D0999" not in out, err


# The lock


@pytest.mark.parametrize("how", ESCAPES)
def test_lock_entry_cannot_lead_out(
    project_dir: Path, cli, outside: Path, how: str
) -> None:
    """A lock naming a file outside the root: build refuses, lint ignores it, the file
    is never deleted."""
    assert cli("build")[0] == ExitCode.SUCCESS
    path = escape(project_dir, outside, how, "arch/decisions/link.md", folder=False)
    lock_path = project_dir / "chancellor.lock"
    lock = json.loads(lock_path.read_text("utf-8"))
    entry = dict(next(iter(lock["documents"].values())))
    entry["output"] = digest((outside / "out.yaml").read_bytes())
    lock["documents"][path] = entry
    lock_path.write_text(json.dumps(lock), "utf-8")
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and "lock document" in err, err
    assert (outside / "out.yaml").is_file()


# CLI arguments


@pytest.mark.parametrize("how", ESCAPES)
def test_lint_files_cannot_lead_out(
    project_dir: Path, cli, outside: Path, how: str
) -> None:
    edit(
        project_dir / "chancellor.yaml",
        lambda d: d["config"]["chancellor"].update(
            linter={"type": "builtin.shell", "command": ["true"]}
        ),
    )
    assert cli("build")[0] == ExitCode.SUCCESS
    path = escape(
        project_dir, outside, how, "arch/decisions/D0998-link.md", folder=False
    )
    code, out, err = cli("lint", "--files", path)
    assert code == ExitCode.CONFIG and "Not a document of any kind" in err and not out


# Write targets and the journal


@symlinks
def test_write_target_symlink_cannot_lead_out(tmp_path: Path, outside: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    (root / "link.yaml").symlink_to(outside / "out.yaml")
    (root / "dir").symlink_to(outside)
    pipeline = Pipeline(root, root / ".chancellor")
    for target in (root / "link.yaml", root / "dir" / "new.md"):
        changes = ChangeSet()
        changes.write(target, b"x", None)
        with pytest.raises(ConfigError, match="outside the project root"):
            pipeline.apply(changes, command="t")
    assert sorted(p.name for p in outside.iterdir()) == ["out.yaml"]
    assert (outside / "out.yaml").read_text("utf-8") == "{}\n"


@pytest.mark.parametrize("path", ["../x.md", "/tmp/x.md", ".chancellor/write.lock"])
def test_journal_path_cannot_lead_out(tmp_path: Path, path: str) -> None:
    """A damaged or edited journal naming a file outside the root or in the state tree:
    recover refuses to touch it and keeps the journal."""
    store = MemoryStore()
    pipeline = Pipeline(tmp_path, tmp_path / ".chancellor", store)
    line = {
        "event": "backup",
        "op": "write",
        "path": path,
        "before": None,
        "after": "x",
    }
    store.files[pipeline.tx_folder / "T" / "journal.ndjson"] = (
        json.dumps({"event": "begin", "ops": [line]}).encode()
        + b"\n"
        + json.dumps(line).encode()
        + b"\n"
    )
    [settlement] = recover(pipeline).failed
    assert "journal path" in str(settlement.failed)
    assert pipeline.incomplete() and set(store.files) == {
        pipeline.tx_folder / "T" / "journal.ndjson"
    }


# Providers


@symlinks
def test_local_provider_manifest_cannot_lead_out(
    project_dir: Path, cli, outside: Path
) -> None:
    folder = add_provider(project_dir)
    manifest = folder / "chancellor-provider.yaml"
    (outside / "m.yaml").write_bytes(manifest.read_bytes())
    manifest.unlink()
    manifest.symlink_to(outside / "m.yaml")
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and "outside the project root" in err, err


@symlinks
def test_local_provider_template_cannot_lead_out(
    project_dir: Path, cli, outside: Path
) -> None:
    folder = add_provider(project_dir)
    template = folder / "templates" / "interface.md.j2"
    (outside / "t.j2").write_bytes(template.read_bytes())
    template.unlink()
    template.symlink_to(outside / "t.j2")
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG and "template folder" in err, err
