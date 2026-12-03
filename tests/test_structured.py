"""The structured mode: `--json-output` and `--json-input` (0.1.0:S0014)."""

import ast
import json
import re
from pathlib import Path
from typing import Any

import pytest

from protonotary import ops
from protonotary.builtin.jkrenzer import models
from protonotary.errors import ExitCode
from protonotary.results import RESULT_MODELS, Envelope, output_schema
from protonotary.yamlio import dump

from .conftest import edit, record
from .test_models import INPUTS
from .test_providers import add_provider

SRC = Path(__file__).parents[1] / "src" / "protonotary"
DOCS = Path(__file__).parents[1] / "docs" / "user" / "cli.md"
STATE = ".protonotary"
DECISION = INPUTS[models.Decision]

try:
    import jsonschema
except (
    ImportError
):  # pragma: no cover - only with the [mcp] extra or a dev install of it
    jsonschema = None


def envelope(out: str) -> dict[str, Any]:
    """The one envelope on stdout, checked against `schema output` (0.1.0:S0014)."""
    assert out.endswith("\n") and out.count("\n") == 1, out
    document = json.loads(out)
    Envelope.model_validate(document)
    if jsonschema is not None:
        jsonschema.validate(document, output_schema())
    return document


@pytest.fixture(name="both")
def fixture_both(cli):
    """Run a command line with `--json-output` and as text: the same exit code, an empty
    stderr and a valid envelope. Returns (envelope, text stdout, text stderr)."""

    def run(*args: str, stdin: str | None = None, code: int | None = None):
        json_code, out, err = cli("--json-output", *args, stdin=stdin)
        assert err == "", err
        found = envelope(out)
        text_code, text_out, text_err = cli(*args, stdin=stdin)
        assert json_code == text_code == found["exit"], (json_code, text_code)
        if code is not None:
            assert json_code == code, found
        assert found["name"] == ExitCode(json_code).name.lower()
        assert (found["error"] is None) == (json_code == 0)
        return found, text_out, text_err

    return run


def failing_linter(project_dir: Path) -> None:
    head = "_api:\n  version: 1.0.0\n  kind: protonotary_provider\nname: extprov\nversion: 1\n"
    folder = add_provider(
        project_dir, head + "linters:\n  strict: models:FailingLinter\n", interfaces=[]
    )
    (folder / "models.py").write_text(
        "from protonotary.api import LintResult, Linter\n\n"
        "class FailingLinter(Linter):\n"
        "    def lint(self, paths, context):\n"
        "        return LintResult(problems=True, output='finding', returncode=1)\n",
        "utf-8",
    )
    edit(
        project_dir / "protonotary.yaml",
        lambda d: (
            d.pop("interface"),
            d["config"]["protonotary"].update(linter={"type": "extprov.strict"}),
        ),
    )


# Every command (0.1.0:S0014 "Conformance")


def test_every_command_without_a_project_change(both, project_dir: Path) -> None:
    del project_dir
    decision = dump(DECISION)
    found, out, _ = both("render", "adr", "-", stdin=decision, code=0)
    assert found["command"] == "render" and found["result"]["markdown"] == out
    assert found["result"]["id"] == "D0001" and found["result"]["lint"] is None
    found, _, err = both("lint", "adr", "-", stdin=decision, code=1)
    assert found["result"] is None and found["error"]["name"] == "config"
    assert found["error"]["message"] in err
    found, out, _ = both("schema", "adr", code=0)
    assert found["result"]["json_schema"] == json.loads(out)
    found, _, _ = both("hash", code=0)
    assert [h["id"] for h in found["result"]["hashes"]][:2] == ["D0000", "D0001"]
    found, _, _ = both("hash", "D0042", code=1)
    assert found["error"]["message"] == "Unknown record IDs: D0042"
    found, out, _ = both("providers", code=0)
    assert found["result"]["providers"][0]["name"] in out
    found, _, _ = both("doctor", code=0)
    assert found["state"] == {
        "incomplete_transactions": [],
        "write_lock": None,
        "pending_proposals": 0,
    }
    found, _, _ = both("build", "--check", code=3)
    assert found["result"]["checked"] and found["error"]["name"] == "drift"
    assert found["error"]["message"] == "`--check` found drift"
    found, _, _ = both("recover", "--check", code=0)
    assert [m["code"] for m in found["messages"]] == ["nothing_to_recover"]
    found, _, _ = both("proposals", code=0)
    assert found["result"] == {"proposals": []}


def test_every_writing_command(both, cli, project_dir: Path) -> None:
    found, _, _ = both("build", code=0)
    assert found["result"]["transaction"] is not None
    found, out, _ = both("explain", "D0001", code=0)
    assert found["result"]["lines"] == out.splitlines()
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0002").update(state="x"),
    )
    found, _, _ = both("propose", code=0)
    proposal = found["result"]["proposal"]["id"]
    assert [m["code"] for m in found["messages"]] == ["staged"]
    assert found["state"]["pending_proposals"] == 1  # the text run stages a second
    found, out, _ = both("proposals", "--show", proposal, code=0)
    assert "".join(d["diff"] for d in found["result"]["diffs"]) == out
    found, _, _ = both("apply", "--check", proposal, code=3)
    assert found["result"]["checked"]
    found, _, _ = both("proposals", "--discard", proposal, "--check", code=3)
    code, out, err = cli("--json-output", "apply", proposal)
    found = envelope(out)
    assert code == 0 and err == "" and found["result"]["transaction"] is not None
    # the text run's proposal staged the same change: applying this one made it stale
    assert "made_stale" in [m["code"] for m in found["messages"]]
    assert found["state"]["pending_proposals"] == 1
    found, _, _ = both("apply", code=ExitCode.BLOCKED)
    assert found["error"]["name"] == "blocked"
    found, _, _ = both("build", "--strict", code=0)


def test_version(both) -> None:
    found, out, _ = both("--version", code=0)
    assert found["command"] == "version" and found["result"] == {"version": out.strip()}
    assert found["state"] is None


def test_usage_errors(both, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    found, _, _ = both("build", "--no-such-option", code=1)
    assert found["command"] == "build" and found["error"]["name"] == "config"
    assert "--no-such-option" in found["error"]["message"]
    found, _, _ = both("nosuch", code=1)
    assert found["command"] is None
    # the project did not load: no state
    found, _, err = both("build", code=1)
    assert found["state"] is None and found["result"] is None
    assert found["error"]["message"] in err


def test_serve_refuses_the_structured_mode(cli) -> None:
    code, out, err = cli("--json-output", "serve")
    assert code == 1 and err == ""
    assert envelope(out)["error"]["message"].startswith("serve speaks MCP")
    serve = json.dumps({"v": 1, "command": "serve"})
    assert cli("--json-input", stdin=serve)[0] == 1


# Envelope contents


def test_render_lint_failure_carries_the_document(both, project_dir: Path) -> None:
    failing_linter(project_dir)
    found, out, err = both("render", "--lint", "adr", "-", stdin=dump(DECISION), code=5)
    assert out == "" and "finding" in err  # text mode: no document (0.1.0:D0048)
    assert found["result"]["markdown"].startswith("---\n")
    assert found["result"]["lint"]["problems"] and found["result"]["lint"]["output"]
    assert found["error"]["name"] == "lint"
    found, out, _ = both("lint", "adr", "-", stdin=dump(DECISION), code=5)
    assert found["result"]["lint"]["output"] == out.strip()


def test_messages_carry_what_text_mode_prints_on_stderr(
    both, project_dir: Path
) -> None:
    both("build")
    (project_dir / "arch" / "decisions" / "D0099-stray.md").write_text("x", "utf-8")
    found, _, err = both("build", code=0)
    untracked = [m for m in found["messages"] if m["code"] == "untracked"]
    assert untracked == [
        {
            "level": "warning",
            "code": "untracked",
            "path": "arch/decisions/D0099-stray.md",
            "text": err.strip(),
        }
    ]


def test_overrides_and_log_records_become_messages(both, project_dir: Path) -> None:
    del project_dir
    found, _, err = both("--set", "wrap_width=80", "hash", code=0)
    override = [m for m in found["messages"] if m["code"] == "override"]
    assert [m["text"] for m in override] == err.splitlines()
    assert override[0]["level"] == "info"


def test_state_block(cli, project_dir: Path) -> None:
    assert cli("propose")[0] == 0
    tx = project_dir / STATE / "tx" / "20260101T000000Z-000000"
    tx.mkdir(parents=True)
    (tx / "journal.ndjson").write_text(
        '{"event": "begin", "ts": "2026-01-01T00:00:00Z", "ops": []}\n'
    )
    (project_dir / STATE / "write.lock").write_text(
        json.dumps({"pid": 1, "host": "h", "command": "build", "tx": None}), "utf-8"
    )
    code, out, err = cli("--json-output", "proposals")
    found = envelope(out)
    assert code == 0 and err == ""
    assert found["state"] == {
        "incomplete_transactions": [
            {"tx": tx.name, "state": "open", "started": "2026-01-01T00:00:00Z"}
        ],
        "write_lock": {
            "pid": 1,
            "host": "h",
            "command": "build",
            "tx": None,
            "started": None,
        },
        "pending_proposals": 1,
    }
    assert [m["code"] for m in found["messages"]] == ["interrupted_write"]
    code, out, _ = cli("--json-output", "build")
    found = envelope(out)
    assert code == ExitCode.BLOCKED and found["error"]["name"] == "blocked"
    assert found["state"]["write_lock"]["pid"] == 1


def test_internal_error(cli, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(project: Any) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(ops, "providers", broken)
    code, out, err = cli("--json-output", "providers")
    found = envelope(out)
    assert code == ExitCode.INTERNAL and err == ""
    assert found["error"]["message"] == "internal error: RuntimeError: boom"
    assert "Traceback" in found["error"]["details"]["traceback"]


def test_stray_output_becomes_messages(cli) -> None:
    code, out, err = cli("--json-output", "--help")
    found = envelope(out)
    assert code == 0 and err == "" and found["result"] is None
    assert found["messages"][0]["code"] == "stdout"
    assert "Usage:" in found["messages"][0]["text"]


# schema output (0.1.0:D0055)


def test_schema_output(cli) -> None:
    code, out, _ = cli("schema", "output")
    assert code == 0 and json.loads(out) == output_schema()
    names = set(output_schema()["$defs"])
    assert {r.__name__ for r in RESULT_MODELS} <= names
    assert {o.result for o in ops.OPERATIONS} <= set(RESULT_MODELS)


# --json-input


def request(command: str, **args: Any) -> str:
    return json.dumps({"v": 1, "command": command, "args": args})


@pytest.mark.usefixtures("project_dir")
def test_request_runs_like_the_command_line(cli) -> None:
    expected = cli("render", "adr", "-", stdin=dump(DECISION))
    assert cli(
        "--json-input", stdin=request("render", kind="adr", record=DECISION)
    ) == (expected)
    code, out, err = cli(
        "--json-input",
        "--json-output",
        stdin=request("render", kind="adr", record=DECISION),
    )
    found = envelope(out)
    assert code == 0 and err == "" and found["result"]["markdown"] == expected[1]
    assert found["command"] == "render"
    code, out, _ = cli(
        "--json-output", "--json-input", stdin=request("build", check=True)
    )
    assert code == ExitCode.DRIFT and envelope(out)["result"]["checked"]
    code, out, _ = cli("--json-input", stdin=request("hash", ids=["D0001", "D0002"]))
    assert code == 0 and [line.split("\t")[0] for line in out.splitlines()] == [
        "D0001",
        "D0002",
    ]
    code, out, _ = cli("--json-output", "--json-input", stdin=request("version"))
    assert code == 0 and envelope(out)["command"] == "version"


def test_request_from_a_file_with_options(cli, project_dir: Path) -> None:
    source = project_dir / "request.json"
    source.write_text(
        json.dumps(
            {
                "v": 1,
                "command": "propose",
                "args": {"kind": "adr", "record": {**DECISION, "title": "Again"}},
                "options": {"data": "protonotary.yaml", "set": {"wrap_width": 80}},
            }
        ),
        "utf-8",
    )
    code, out, err = cli("--json-output", "--json-input", str(source))
    found = envelope(out)
    assert code == 0 and err == "", found
    assert found["result"]["proposal"]["command"].startswith("propose")
    codes = [m["code"] for m in found["messages"]]
    assert "override" in codes and "staged" in codes
    assert found["state"]["pending_proposals"] == 1


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("not json", "not JSON"),
        (json.dumps({"v": 2, "command": "build"}), "- v:"),
        (json.dumps({"v": 1, "command": "nosuch"}), "unknown command 'nosuch'"),
        (request("build", force=True), "args.force"),
        (request("build", check="yes"), "args.check"),
        (request("hash", ids="D0001"), "args.ids"),
        (request("propose", record={"id": "D0001"}), "args.record needs args.kind"),
        (request("render", kind="adr"), "args.record"),
        (json.dumps({"v": 1, "command": "build", "extra": 1}), "- extra:"),
    ],
)
@pytest.mark.usefixtures("project_dir")
def test_invalid_requests_exit_1(cli, text: str, words: str) -> None:
    code, out, err = cli("--json-output", "--json-input", stdin=text)
    found = envelope(out)
    assert code == 1 and err == "" and found["error"]["name"] == "config"
    assert words in found["error"]["message"], found["error"]["message"]
    assert found["result"] is None
    code, _, err = cli("--json-input", stdin=text)
    assert code == 1 and words in err


@pytest.mark.usefixtures("project_dir")
def test_request_with_arguments_on_the_command_line(cli) -> None:
    code, _, err = cli("--json-input", "build", stdin=request("build"))
    assert code == 1 and "on the command line as well" in err
    code, _, err = cli(
        "--data",
        "protonotary.yaml",
        "--json-input",
        stdin=json.dumps(
            {"v": 1, "command": "hash", "options": {"data": "protonotary.yaml"}}
        ),
    )
    assert code == 1 and "options.data and --data" in err
    assert cli("--json-input", "missing.json")[0] == 1


# Message codes are documented (0.1.0:S0014 "a stable name")


def message_codes() -> set[str]:
    """Every constant message code in the source: `say(level, code, ...)`, `Message(code=)`
    and the log codes."""
    codes: set[str] = {"stdout", "stderr", "log"}
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = (
                func.attr
                if isinstance(func, ast.Attribute)
                else getattr(func, "id", "")
            )
            if name == "say" and len(node.args) > 1:
                code = node.args[1]
            elif name == "Message":
                code = next((k.value for k in node.keywords if k.arg == "code"), None)
            else:
                continue
            if isinstance(code, ast.Constant):
                codes.add(code.value)
    from protonotary.cli import _LOG_CODES  # pylint: disable=import-outside-toplevel

    return codes | set(_LOG_CODES.values())


def test_message_codes_are_documented() -> None:
    documented = set(re.findall(r"^\| `([a-z_]+)` +\|", DOCS.read_text("utf-8"), re.M))
    codes = message_codes()
    assert len(codes) > 10
    assert codes <= documented, sorted(codes - documented)
