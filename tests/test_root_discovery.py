"""Finding the project root: a named root, else `root_discovery` (0.1.0:D0061, 0.1.0:D0062).

Every project here lives in `tmp_path` with its own markers, never below this repository
(incident F-23): `repo/` holds a `pyproject.toml`, `repo/sample/` the sample's data file.
"""

import logging
import shutil
from pathlib import Path

import pytest

from protonotary.errors import ConfigError, ExitCode
from protonotary.paths import RootOptions, locate
from protonotary.project import Project

from .conftest import SAMPLE, edit

DOCUMENT = "arch/decisions/D0001-yaml-storage.md"


@pytest.fixture(name="repo")
def repo_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with the sample project in its subfolder `sample/`, which has no marker of
    its own and is the working directory."""
    repo = tmp_path / "repo"
    sample = repo / "sample"
    sample.mkdir(parents=True)
    (repo / "pyproject.toml").write_text("", "utf-8")
    shutil.copy(SAMPLE / "protonotary.yaml", sample / "protonotary.yaml")
    monkeypatch.chdir(sample)
    return repo


def set_discovery(repo: Path, value: object) -> None:
    edit(
        repo / "sample" / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(root_discovery=value),
    )


# The preference


def test_data_file_folder_is_the_root_by_default(repo: Path, cli) -> None:
    """F-23: a data file in a subfolder without a marker of its own builds in that subfolder,
    not in the repository around it."""
    code, _, _ = cli("build")
    assert code == 0
    assert (repo / "sample" / DOCUMENT).is_file()
    assert (repo / "sample" / "protonotary.lock").is_file()
    assert not (repo / "arch").exists() and not (repo / "protonotary.lock").exists()
    location = Project.load().location
    assert location is not None
    assert (location.root, location.rule, location.source) == (
        repo / "sample",
        "data-file",
        "default",
    )


def test_data_file_rule_takes_the_folder_of_a_data_file_of_any_name(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = repo / "sample" / "records.yaml"
    (repo / "sample" / "protonotary.yaml").rename(other)
    monkeypatch.chdir(tmp_path)
    assert Project.load(other).root == repo / "sample"


def test_repository_from_the_configuration(repo: Path, cli) -> None:
    """`repository` keeps the rule until 0.1.0a1, the subfolder rule included."""
    set_discovery(repo, "repository")
    assert cli("build")[0] == 0
    assert (repo / DOCUMENT).is_file() and (repo / "protonotary.lock").is_file()
    assert not (repo / "sample" / "arch").exists()
    location = Project.load().location
    assert location is not None
    assert (location.root, location.rule, location.source) == (
        repo,
        "repository",
        "configuration",
    )


def test_repository_without_a_marker_takes_the_data_file_folder(
    repo: Path,
) -> None:
    (repo / "pyproject.toml").unlink()
    assert (
        Project.load(root=RootOptions(discovery="repository")).root == repo / "sample"
    )


def test_a_marker_in_the_data_file_folder_wins_under_repository(repo: Path) -> None:
    (repo / "sample" / ".git").mkdir()
    assert (
        Project.load(root=RootOptions(discovery="repository")).root == repo / "sample"
    )


def test_option_over_environment_over_configuration(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_discovery(repo, "data-file")
    monkeypatch.setenv("PROTONOTARY_ROOT_DISCOVERY", "repository")
    location = Project.load().location
    assert location is not None
    assert (location.root, location.source) == (repo, "environment")
    location = Project.load(root=RootOptions(discovery="data-file")).location
    assert location is not None
    assert (location.root, location.source) == (repo / "sample", "option")


def test_root_discovery_option_on_the_command_line(repo: Path, cli) -> None:
    assert cli("--root-discovery", "repository", "build")[0] == 0
    assert (repo / DOCUMENT).is_file()


def test_reload_keeps_the_root(repo: Path) -> None:
    project = Project.load(root=RootOptions(discovery="repository"))
    assert project.reload().root == repo


# A named root


def test_named_root_wins_over_every_preference(
    repo: Path, cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_discovery(repo, "data-file")
    monkeypatch.setenv("PROTONOTARY_ROOT_DISCOVERY", "data-file")
    code, _, _ = cli("--root", str(repo), "--root-discovery", "data-file", "build")
    assert code == 0 and (repo / DOCUMENT).is_file()
    location = Project.load(root=RootOptions(root=repo)).location
    assert location is not None and (location.root, location.rule) == (repo, "--root")


def test_root_option_over_environment(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PROTONOTARY_ROOT", str(tmp_path))
    location = Project.load().location
    assert location is not None
    assert (location.root, location.rule) == (tmp_path, "$PROTONOTARY_ROOT")
    assert Project.load(root=RootOptions(root=repo)).root == repo


def test_relative_root_resolves_against_the_working_directory(repo: Path) -> None:
    assert Project.load(root=RootOptions(root=Path(".."))).root == repo


def test_named_root_search_never_goes_above_the_root(repo: Path, cli) -> None:
    """The data file lies above the named root: not found, although the working directory's
    parents hold one."""
    deeper = repo / "sample" / "deeper"
    deeper.mkdir()
    code, _, err = cli("--root", str(deeper), "build")
    assert code == ExitCode.CONFIG and "No protonotary.yaml found" in err


def test_named_root_search_starts_at_the_root_from_outside(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "protonotary.yaml").write_text("not: read\n", "utf-8")
    monkeypatch.chdir(outside)
    project = Project.load(root=RootOptions(root=repo / "sample"))
    assert project.data_file == repo / "sample" / "protonotary.yaml"
    assert project.root == repo / "sample"


def test_named_root_search_starts_at_the_working_directory_inside(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the root at `repo`, the search from `repo/sample` finds `sample`'s data file,
    while the root stays `repo`."""
    project = Project.load(root=RootOptions(root=repo))
    assert project.data_file == repo / "sample" / "protonotary.yaml"
    assert project.root == repo
    monkeypatch.chdir(repo)
    assert locate(None, RootOptions(root=repo)).data_file is None


def test_named_root_without_data_file_is_the_defaults_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    named = tmp_path / "project"
    named.mkdir()
    project = Project.load(require_data=False, root=RootOptions(root=named))
    assert project.data_file is None and project.root == named


def test_without_a_data_file_the_root_is_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No data file and no named root (`init` in an empty folder): the working directory,
    whatever lies above it (0.1.0:D0062)."""
    (tmp_path / "pyproject.toml").write_text("", "utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    location = locate(None, RootOptions(discovery="repository"))
    assert (location.data_file, location.root, location.rule) == (
        None,
        empty,
        "working directory",
    )


# Errors: exit 1, configuration (0.1.0:S0005)


@pytest.mark.parametrize(
    ("args", "env", "message"),
    [
        (["--root", "missing"], {}, "--root: missing is not an existing folder"),
        ([], {"PROTONOTARY_ROOT": "missing"}, "$PROTONOTARY_ROOT: missing is not an"),
        (["--root", "protonotary.yaml"], {}, "is not an existing folder"),
        (
            ["--root-discovery", "nearest"],
            {},
            "--root-discovery: unknown root discovery",
        ),
        (
            [],
            {"PROTONOTARY_ROOT_DISCOVERY": "git"},
            "$PROTONOTARY_ROOT_DISCOVERY: unknown root discovery 'git'",
        ),
        (
            ["--root", ".", "--root-discovery", "nearest"],
            {},
            "--root-discovery: unknown root discovery",
        ),
        (
            ["--set", "root_discovery=repository"],
            {},
            "--set root_discovery: the project root is found before --set applies",
        ),
    ],
)
def test_root_errors_exit_1(
    repo: Path,
    cli,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    env: dict[str, str],
    message: str,
) -> None:
    del repo
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    code, out, err = cli(*args, "build")
    assert code == ExitCode.CONFIG and message in err and not out


def test_unknown_configured_value_exits_1(repo: Path, cli) -> None:
    set_discovery(repo, "nearest")
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG
    assert "config.protonotary.root_discovery: unknown root discovery 'nearest'" in err
    # A named root makes the preference moot, but the configuration still validates it.
    assert cli("--root", str(repo), "build")[0] == ExitCode.CONFIG


@pytest.mark.parametrize("via_env", [False, True])
def test_data_file_outside_a_named_root_exits_1(
    repo: Path, tmp_path: Path, cli, monkeypatch: pytest.MonkeyPatch, via_env: bool
) -> None:
    other = tmp_path / "other"
    other.mkdir()
    data = str(repo / "sample" / "protonotary.yaml")
    if via_env:
        monkeypatch.setenv("PROTONOTARY_DATA", data)
        code, _, err = cli("--root", str(other), "build")
    else:
        code, _, err = cli("--root", str(other), "--data", data, "build")
    assert code == ExitCode.CONFIG and "lies outside the named project root" in err
    with pytest.raises(ConfigError, match="outside the named project root"):
        Project.load(Path(data), root=RootOptions(root=other))


def test_root_discovery_in_an_included_file_exits_1(repo: Path, cli) -> None:
    sample = repo / "sample"
    (sample / "more.yaml").write_text(
        "config:\n  protonotary:\n    root_discovery: repository\n", "utf-8"
    )
    edit(
        sample / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(include=["more.yaml"]),
    )
    code, _, err = cli("build")
    assert code == ExitCode.CONFIG
    assert "config.protonotary.root_discovery must be set in the main data file" in err


# Digest and schema


def test_preference_stays_out_of_the_config_digest(
    project_dir: Path, cli, tmp_path: Path
) -> None:
    """`project_dir` holds its own `pyproject.toml`: both rules find the same root, and
    neither the preference nor a named root changes the digest or drifts the lock."""
    plain = Project.load().config_digest
    assert cli("build")[0] == 0
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(root_discovery="repository"),
    )
    assert Project.load().config_digest == plain
    assert cli("build", "--check")[0] == 0
    assert (
        cli(
            "--root", str(tmp_path), "--root-discovery", "data-file", "build", "--check"
        )[0]
        == 0
    )


def test_schema_config_lists_root_discovery(project_dir: Path, cli) -> None:
    del project_dir
    code, out, _ = cli("schema", "config")
    assert code == 0 and "root_discovery" in out and "data-file" in out


# What doctor and -v report


def test_doctor_notes_the_root_and_the_repository_above(repo: Path, cli) -> None:
    code, out, _ = cli("doctor")
    assert code == 0
    sample = repo / "sample"
    assert (
        f"note: project root: {sample}, found by root_discovery data-file (default)"
        in out
    )
    assert (
        f"note: {repo} above the project root holds pyproject.toml; root_discovery "
        "repository would make it the root" in out
    )


@pytest.mark.parametrize(
    ("args", "env", "found_by"),
    [
        (["--root-discovery", "repository"], {}, "root_discovery repository (option)"),
        ([], {"PROTONOTARY_ROOT_DISCOVERY": "repository"}, "repository (environment)"),
        (["--root", "{repo}"], {}, "found by --root"),
        ([], {"PROTONOTARY_ROOT": "{repo}"}, "found by $PROTONOTARY_ROOT"),
    ],
)
def test_doctor_names_the_rule(
    repo: Path,
    cli,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    env: dict[str, str],
    found_by: str,
) -> None:
    for name, value in env.items():
        monkeypatch.setenv(name, value.format(repo=repo))
    code, out, _ = cli(*[a.format(repo=repo) for a in args], "doctor")
    assert code == 0
    assert f"note: project root: {repo}, found by " in out and found_by in out
    assert "would make it the root" not in out  # only under data-file


def test_doctor_names_the_configured_rule(repo: Path, cli) -> None:
    set_discovery(repo, "repository")
    out = cli("doctor")[1]
    assert (
        f"note: project root: {repo}, found by root_discovery repository (configuration)"
        in out
    )


def test_doctor_gives_no_hint_when_the_root_holds_the_marker(
    project_dir: Path, cli
) -> None:
    code, out, _ = cli("doctor")
    assert code == 0
    assert (
        f"note: project root: {project_dir}, found by root_discovery data-file" in out
    )
    assert "would make it the root" not in out


def test_doctor_reports_a_root_error_as_a_problem(repo: Path, cli) -> None:
    del repo
    code, out, _ = cli("--root", "missing", "doctor")
    assert code == ExitCode.CONFIG
    assert "problem: --root: missing is not an existing folder" in out


def test_verbose_logs_the_root(repo: Path, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="protonotary.project"):
        Project.load()
    assert (
        f"project root: {repo / 'sample'}, found by root_discovery data-file"
        in caplog.text
    )
    assert (
        f"{repo} above the project root holds pyproject.toml; root_discovery "
        "repository would make it the root" in caplog.text
    )


# doctor and untracked documents (0.1.0:D0035, 0.1.0:S0006)


@pytest.mark.parametrize("lock", ["kept", "deleted"])
def test_doctor_exits_1_on_an_untracked_document(
    project_dir: Path, cli, lock: str
) -> None:
    """A file named like a document that no record produces and no lock lists is a problem,
    with or without a lock."""
    assert cli("build")[0] == 0
    assert cli("doctor")[0] == 0
    if lock == "deleted":
        (project_dir / "protonotary.lock").unlink()
    (project_dir / "arch" / "decisions" / "D0099-left-behind.md").write_text(
        "old\n", "utf-8"
    )
    code, out, _ = cli("doctor")
    assert code == ExitCode.CONFIG
    assert "problem: untracked: arch/decisions/D0099-left-behind.md" in out


def test_doctor_exits_1_on_an_untracked_document_in_a_subfolder_project(
    repo: Path, cli
) -> None:
    """F-23: the subfolder project's own lock and folders are checked, not the repository's."""
    assert cli("build")[0] == 0
    (repo / "arch" / "decisions").mkdir(parents=True)
    (repo / "protonotary.lock").write_text("{}", "utf-8")
    stray = repo / "sample" / "arch" / "decisions" / "D0099-left-behind.md"
    stray.write_text("old\n", "utf-8")
    code, out, _ = cli("doctor")
    assert code == ExitCode.CONFIG
    assert "problem: untracked: arch/decisions/D0099-left-behind.md" in out
