"""Faults on the user's side end with exit 1 or 2 and a short message, never as an internal
error (6) with a traceback (0.1.0:D0010): files that are not UTF-8, code that fails on
import, templates that fail at render time, bad linter arguments, `--set` under doctor.
"""

from pathlib import Path

import pytest

from protonotary.errors import ExitCode

from .conftest import edit, record
from .test_providers import MANIFEST, add_provider

NOT_UTF8 = b"\xff\xfe"


def assert_clean(err: str) -> None:
    assert "Traceback" not in err and "internal error" not in err


def test_data_file_not_utf8(cli, project_dir: Path) -> None:
    data = project_dir / "protonotary.yaml"
    data.write_bytes(NOT_UTF8 + data.read_bytes())
    for command in (["build"], ["build", "--check"], ["hash"]):
        code, _, err = cli(*command)
        assert code == ExitCode.CONFIG and "not UTF-8 text (byte 0xff" in err, err
        assert_clean(err)
    code, out, err = cli("doctor")
    assert code == ExitCode.CONFIG and "problem:" in out and "not UTF-8" in out
    assert_clean(err)


@pytest.mark.parametrize("kind_data", [False, True])
def test_included_or_kind_data_file_not_utf8(
    cli, project_dir: Path, kind_data: bool
) -> None:
    (project_dir / "more.yaml").write_bytes(NOT_UTF8 + b"{}\n")
    setting = (
        {"kinds": {"requirements": {"data": "more.yaml"}}}
        if kind_data
        else {"include": ["more.yaml"]}
    )
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(setting),
    )
    code, _, err = cli("build", "--check")
    assert code == ExitCode.CONFIG and "more.yaml: not UTF-8 text" in err, err
    assert_clean(err)


def test_render_input_not_utf8(cli, project_dir: Path) -> None:
    (project_dir / "rec.yaml").write_bytes(b"title: \xff\n")
    for command in (["render", "adr", "rec.yaml"], ["lint", "adr", "rec.yaml"]):
        code, out, err = cli(*command)
        assert code == ExitCode.CONFIG and "rec.yaml: not UTF-8 text" in err, err
        assert not out
        assert_clean(err)


def test_lock_not_utf8_is_rebuilt(cli, project_dir: Path) -> None:
    """A lock that cannot be read is ignored and rewritten, never an error (lock.py)."""
    assert cli("build")[0] == ExitCode.SUCCESS
    lock = project_dir / "protonotary.lock"
    good = lock.read_bytes()
    lock.write_bytes(NOT_UTF8 + b"{")
    code, out, err = cli("build", "--check")
    assert code == ExitCode.DRIFT and "stale\tprotonotary.lock" in out
    assert_clean(err)
    code, out, err = cli("build")
    assert code == ExitCode.SUCCESS and lock.read_bytes() == good
    assert_clean(err)


def test_template_not_utf8(cli, project_dir: Path) -> None:
    folder = add_provider(project_dir)
    (folder / "templates" / "interface.md.j2").write_bytes(NOT_UTF8 + b"# {{ id }}\n")
    code, _, err = cli("build", "--check")
    assert code == ExitCode.CONFIG, err
    assert "template interface.md.j2: not UTF-8 text" in err
    assert_clean(err)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("{{ 1 / 0 }}", "ZeroDivisionError: division by zero"),
        ("{{ '' | required_text('title') }}", "title must be a nonempty string"),
        ("{{ [] | required_list('partners') }}", "partners must be a nonempty list"),
        ("{% include 'extprov/missing.md.j2' %}", "extprov/missing.md.j2"),
        ("{{ nosuchvar }}", "on I0001: 'nosuchvar' is undefined"),
    ],
)
def test_template_runtime_errors_exit_1(
    cli, project_dir: Path, body: str, message: str
) -> None:
    add_provider(project_dir, template="# {{ id }}\n" + body + "\n")
    for command in (["build"], ["build", "--check"]):
        code, out, err = cli(*command)
        assert code == ExitCode.CONFIG and message in err, err
        assert "template extprov/interface.md.j2" in err
        assert_clean(err)
        assert "arch/interface" not in out
    record_input = "id: I0001\ntitle: Bus\nprotocol: CAN\n"
    code, out, err = cli("render", "interface", "-", stdin=record_input)
    assert code == ExitCode.CONFIG and message in err and not out
    assert_clean(err)


RAISES = 'raise RuntimeError("boom at import")\n'


@pytest.mark.parametrize("setting", ["data_model", "model"])
def test_module_failing_on_import_exits_1(
    cli, project_dir: Path, code_dir: Path, setting: str
) -> None:
    (code_dir / "a1_badmod.py").write_text(RAISES, "utf-8")
    value = "a1_badmod:Root"
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
            {setting: value}
            if setting == "data_model"
            else {"kinds": {"decisions": {"model": value}}}
        ),
    )
    code, _, err = cli("build", "--check")
    assert code == ExitCode.CONFIG, err
    assert "a1_badmod failed to load: RuntimeError: boom at import" in err
    assert_clean(err)


def test_provider_module_failing_on_import_exits_1(
    cli, project_dir: Path, code_dir: Path
) -> None:
    (code_dir / "a1_badprov.py").write_text(RAISES, "utf-8")
    manifest = MANIFEST[: MANIFEST.index("kinds:")]
    manifest += "linters:\n  broken: a1_badprov:Linter\n"
    add_provider(project_dir, manifest, interfaces=[])
    edit(project_dir / "protonotary.yaml", lambda d: d.pop("interface"))
    code, _, err = cli("build", "--check")
    assert code == ExitCode.CONFIG, err
    assert "Provider extprov: a1_badprov failed to load: RuntimeError" in err
    assert_clean(err)


def test_union_members_stay_out_of_error_locations(cli, project_dir: Path) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0001").update(
            tags=["storage", {"area": 1.5}]
        ),
    )
    code, _, err = cli("build", "--check")
    assert code == ExitCode.INPUT, err
    assert "- decisions.records[0].tags[1]: Input should be a valid string" in err
    assert "- decisions.records[0].tags[1].area: Input should be a valid string" in err
    assert "function-after" not in err and "constrained-str" not in err


@pytest.mark.parametrize("command", [["build", "--check"], ["doctor"]])
def test_linter_arguments_are_validated_by_every_command(
    cli, project_dir: Path, command: list[str]
) -> None:
    """Not only `lint`: a typo in the linter's arguments fails build and doctor too, with
    the nearest valid key and the loaded providers (0.1.0:R0012)."""
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["config"]["protonotary"].update(
            linter={"type": "builtin.shell", "command": ["true"], "inptu": "paths"}
        ),
    )
    code, out, err = cli(*command)
    assert code == ExitCode.CONFIG
    text = out + err
    assert "Invalid arguments for linter builtin.shell:" in text
    assert "config.protonotary.linter.inptu: Extra inputs are not permitted" in text
    assert "did you mean input?" in text and "providers loaded: builtin" in text


@pytest.mark.usefixtures("project_dir")
def test_a_set_linter_key_fails_instead_of_drift(cli) -> None:
    assert cli("build")[0] == ExitCode.SUCCESS
    code, _, err = cli("--set", "linter.typo=1", "build", "--check")
    assert code == ExitCode.CONFIG and "linter" in err


def test_doctor_honours_set(cli, project_dir: Path) -> None:
    code, out, _ = cli("--set", "wrap_width=abc", "doctor")
    assert code == ExitCode.CONFIG
    assert "problem: Invalid configuration" in out and "wrap_width" in out
    (project_dir / "pyproject.toml").write_text(
        "[tool.pymarkdown]\nplugins.md013.line_length = 80\n", "utf-8"
    )
    assert cli("doctor")[0] == ExitCode.CONFIG  # 100 against 80
    code, out, _ = cli("--set", "wrap_width=80", "doctor")
    assert code == ExitCode.SUCCESS, out
