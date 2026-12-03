"""Output paths: the lock and the snapshot never overwrite an input, a document or each other,
and document paths must work on every platform."""

import textwrap
from pathlib import Path

import pytest

from protonotary.build import plan
from protonotary.canonical import digest
from protonotary.errors import ConfigError, ExitCode
from protonotary.paths import portable_path_problem
from protonotary.project import Project
from protonotary.write import ChangeSet

from .conftest import edit, record
from .test_providers import add_provider


def tree(root: Path) -> dict[str, bytes]:
    """Every file below `root` but the state tree, with its bytes."""
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".protonotary" not in p.parts
    }


def configure(project_dir: Path, **settings: object) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(settings),
    )


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (
            ["--set", "lock=protonotary.yaml"],
            "lock: protonotary.yaml is also the data file",
        ),
        (
            ["--set", "snapshot=protonotary.yaml"],
            "snapshot: protonotary.yaml is also the data file",
        ),
        (
            ["--set", "snapshot=protonotary.lock"],
            "lock: protonotary.lock is also the snapshot",
        ),
        (
            ["--set", "lock=arch/decisions/D0001-yaml-storage.md"],
            "is also the document of D0001",
        ),
        (
            ["--set", "snapshot=arch/decisions/D0000-decision-core.md"],
            "is also the document of D0000",
        ),
        (["--set", "lock=PROTONOTARY.YAML"], "is also the data file"),
    ],
)
@pytest.mark.parametrize("check", [False, True])
def test_output_over_an_input_or_document_is_refused(
    cli, project_dir: Path, args: list[str], message: str, check: bool
) -> None:
    """Refused before anything is written, also under --check (0.1.0:D0051 scope plus the
    overlap rule); the next plain build is unaffected."""
    assert cli("build")[0] == ExitCode.SUCCESS
    before = tree(project_dir)
    code, out, err = cli(*args, "build", *(["--check"] if check else []))
    assert code == ExitCode.CONFIG, err
    assert message in err and "Traceback" not in err and not out
    assert tree(project_dir) == before
    assert cli("recover", "--check")[0] == ExitCode.SUCCESS  # no open transaction
    assert cli("build", "--check")[0] == ExitCode.SUCCESS


def test_output_over_an_include_or_kind_data_file_is_refused(
    project_dir: Path,
) -> None:
    (project_dir / "more.yaml").write_text("{}\n", "utf-8")
    configure(
        project_dir,
        include=["more.yaml"],
        kinds={"requirements": {"data": "data/requirements.yaml"}},
    )
    project = Project.load(overrides={"lock": "more.yaml"})
    with pytest.raises(ConfigError, match="lock: more.yaml is also the data file"):
        plan(project)
    # A kind's data file counts even before it exists: the lock must not take its place.
    project = Project.load(overrides={"snapshot": "data/requirements.yaml"})
    with pytest.raises(
        ConfigError,
        match="snapshot: data/requirements.yaml is also the data file of requirements",
    ):
        plan(project)


def test_output_over_a_loader_config_file_is_refused(project_dir: Path) -> None:
    tool = project_dir / "tools" / "loader.py"
    tool.parent.mkdir()
    tool.write_text(
        textwrap.dedent("""
            from protonotary.api import ConfigLoader, LoadedConfig

            class FromFile(ConfigLoader):
                def load(self):
                    return LoadedConfig(data={}, origin="settings.yaml",
                                        sources=("settings.yaml",))
            """),
        "utf-8",
    )
    (project_dir / "settings.yaml").write_text("{}\n", "utf-8")
    configure(project_dir, loaders=["tools/loader.py:FromFile", "builtin.data_file"])
    project = Project.load(overrides={"lock": "settings.yaml"})
    with pytest.raises(ConfigError, match=f"lock: settings.yaml {READS}"):
        plan(project)


def test_output_over_a_local_template_is_refused(project_dir: Path) -> None:
    add_provider(project_dir)
    target = "arch/providers/extprov/templates/interface.md.j2"
    project = Project.load(overrides={"snapshot": target})
    with pytest.raises(ConfigError, match=f"snapshot: {target} {READS}"):
        plan(project)


READS = "is also a file protonotary reads while loading"

ROOT_MODEL = """
from protonotary.api import ProjectModel


class Root(ProjectModel):
    pass
"""

LINTER = """
from protonotary.linting import ShellLinter


class Mine(ShellLinter):
    pass
"""


@pytest.mark.parametrize("marker", ["pyproject.toml", ".git"])
def test_output_over_a_root_marker_is_refused(
    cli, project_dir: Path, marker: str
) -> None:
    """The files that find the root are inputs too; a `.git` file (a worktree) as well."""
    if marker == ".git":
        (project_dir / ".git").write_text("gitdir: ../repo/.git/worktrees/x\n", "utf-8")
    before = (project_dir / marker).read_bytes()
    code, _, err = cli("--set", f"lock={marker}", "build")
    assert code == ExitCode.CONFIG and f"lock: {marker} {READS}" in err, err
    assert (project_dir / marker).read_bytes() == before


def test_output_over_a_provider_manifest_is_refused(cli, project_dir: Path) -> None:
    """Every file the load reads is protected (0.1.0:D0052), not only data and templates."""
    add_provider(project_dir)
    assert cli("build")[0] == ExitCode.SUCCESS
    target = "arch/providers/extprov/protonotary-provider.yaml"
    before = (project_dir / target).read_bytes()
    code, _, err = cli("--set", f"lock={target}", "build")
    assert code == ExitCode.CONFIG and f"lock: {target} {READS}" in err, err
    assert (project_dir / target).read_bytes() == before


@pytest.mark.parametrize(
    ("setting", "source"),
    [
        ({"data_model": "ext/code.py:Root"}, ROOT_MODEL),
        ({"linter": {"type": "ext/code.py:Mine", "command": ["true"]}}, LINTER),
        (
            {"kinds": {"decisions": {"model": "ext/code.py:TracedDecision"}}},
            "from tests.traced import TracedDecision\n",
        ),
    ],
)
def test_output_over_a_python_file_named_by_path_is_refused(
    cli, project_dir: Path, setting: dict, source: str
) -> None:
    (project_dir / "ext").mkdir()
    (project_dir / "ext" / "code.py").write_text(textwrap.dedent(source), "utf-8")
    configure(project_dir, **setting)
    if "kinds" in setting:
        edit(
            project_dir / "protonotary.yaml",
            lambda d: [r.update(source=["x"]) for r in d["decisions"]["records"]],
        )
    before = (project_dir / "ext" / "code.py").read_bytes()
    for args in (["build", "--check"], ["build"]):
        code, _, err = cli("--set", "snapshot=ext/code.py", *args)
        assert code == ExitCode.CONFIG and f"snapshot: ext/code.py {READS}" in err, err
    assert (project_dir / "ext" / "code.py").read_bytes() == before


def test_output_over_a_local_provider_module_is_refused(project_dir: Path) -> None:
    folder = add_provider(project_dir)
    (folder / "lint.py").write_text(textwrap.dedent(LINTER), "utf-8")
    manifest = (folder / "protonotary-provider.yaml").read_text("utf-8")
    (folder / "protonotary-provider.yaml").write_text(
        manifest + "linters:\n  mine: lint:Mine\n", "utf-8"
    )
    target = "arch/providers/extprov/lint.py"
    with pytest.raises(ConfigError, match=f"lock: {target} {READS}"):
        plan(Project.load(overrides={"lock": target}))


def test_snapshot_over_a_document_only_the_lock_lists_is_refused(
    cli, project_dir: Path
) -> None:
    """An orphan the lock still lists is protonotary's file: the snapshot would replace it in
    the same change set that deletes it."""
    assert cli("build")[0] == ExitCode.SUCCESS
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0002").update(short_title="Renamed"),
    )
    old = "arch/decisions/D0002-render-documents-without-network-access.md"
    code, _, err = cli("--set", f"snapshot={old}", "build")
    assert code == ExitCode.CONFIG
    assert f"snapshot: {old} is also a document the lock lists" in err
    assert (project_dir / old).is_file()


def test_snapshot_rewrites_its_own_earlier_file(cli, project_dir: Path) -> None:
    configure(project_dir, snapshot="data.json")
    assert cli("build")[0] == ExitCode.SUCCESS
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0001").update(title="Store Data as YAML"),
    )
    code, out, _ = cli("build")
    assert code == ExitCode.SUCCESS and "changed\tdata.json" in out


@pytest.mark.usefixtures("project_dir")
def test_doctor_reports_an_overlap_as_a_problem(cli) -> None:
    code, out, _ = cli("--set", "lock=protonotary.yaml", "doctor")
    assert code == ExitCode.CONFIG
    assert "problem: lock: protonotary.yaml is also the data file" in out


def test_change_set_refuses_two_operations_on_one_path(tmp_path: Path) -> None:
    changes = ChangeSet()
    changes.write(tmp_path / "a", b"x", None)
    with pytest.raises(ValueError, match="two operations"):
        changes.delete(tmp_path / "sub" / ".." / "a", digest(b"x"))


# Document paths that do not work on every platform (m-5, m-6)


@pytest.mark.parametrize(
    ("record_id", "message"),
    [
        ("sub/I1", "must be a single name"),
        ("I2:stream", "contains ':', which Windows does not allow"),
        ("CON", "a device name Windows reserves"),
        ("lpt1", "a device name Windows reserves"),
    ],
)
def test_unportable_document_names_are_refused(
    cli, project_dir: Path, record_id: str, message: str
) -> None:
    add_provider(
        project_dir,
        interfaces=[
            {
                "id": record_id,
                "uuid": "5f0c7d9e-2b1a-4e3c-9d8f-7a6b5c4d3e2f",
                "title": "Bus",
                "protocol": "CAN",
            }
        ],
    )
    for args in (["build", "--check"], ["build"]):
        code, _, err = cli(*args)
        assert code == ExitCode.CONFIG and message in err, err
        assert "Traceback" not in err
    assert not (project_dir / "arch" / "interface").exists()


def test_long_titles_are_refused_at_plan_time(cli, project_dir: Path) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0002").update(
            title=" ".join(["longword"] * 40), short_title=None
        ),
    )
    for args in (["build", "--check"], ["build"]):
        code, _, err = cli(*args)
        assert code == ExitCode.CONFIG, err
        assert "document of D0002" in err and "more than 240" in err
        assert "short_title" in err


def test_long_name_component_is_refused() -> None:
    assert portable_path_problem("a/" + "é" * 128 + ".md") is not None  # 256 + 3 bytes
    assert portable_path_problem("a/" + "e" * 120 + ".md") is None
    assert "ends in a space or a dot" in str(portable_path_problem("docs./I1.md"))
