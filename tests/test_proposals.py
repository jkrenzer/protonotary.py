"""Proposals: `propose`, `proposals`, `apply`, and data write-back (0.1.0:S0012, 0.1.0:S0011,
0.1.0:S0002 "Writing data")."""

import difflib
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from protonotary import ops
from protonotary.builtin.jkrenzer import models
from protonotary.canonical import digest
from protonotary.errors import ConfigError, ExitCode, WriteFailed
from protonotary.project import Project
from protonotary.write import FailingStore, MemoryStore, Pipeline
from protonotary.write.proposals import CHANGE_SET_NAME, Proposals
from protonotary.write.recover import recover
from protonotary.yamlio import dump

from .test_models import valid
from .test_write_pipeline import (
    Crash,
    dead_lock,
    five_files,
    gone_pid,
    journals,
    project_files,
    tree,
)

STATE = ".protonotary"


def pending(root: Path) -> list[str]:
    folder = root / STATE / "proposals"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def write_input(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(dump(data), encoding="utf-8")
    return path


def line_changes(before: str, after: str) -> tuple[list[str], list[str]]:
    """Lines removed from and added to `before`, in order."""
    diff = list(difflib.ndiff(before.splitlines(), after.splitlines()))
    return (
        [line[2:] for line in diff if line.startswith("- ")],
        [line[2:] for line in diff if line.startswith("+ ")],
    )


def decision(record_id: str, **changes: Any) -> dict[str, Any]:
    return valid(models.Decision, id=record_id, **changes)


# The build form


def test_propose_stages_what_build_would_write(project_dir: Path, cli) -> None:
    before = tree(project_dir)
    code, out, err = cli("propose")
    assert code == 0 and "staged proposal" in err
    proposal = out.strip()
    assert pending(project_dir) == [proposal]
    assert tree(project_dir) == before  # nothing in the project is written
    change_set = json.loads(
        (project_dir / STATE / "proposals" / proposal / CHANGE_SET_NAME).read_text()
    )
    assert change_set["v"] == 1 and change_set["id"] == proposal
    assert change_set["source"] == "cli" and change_set["command"] == "propose"
    assert {"op", "path", "base", "after", "staged"} == set(change_set["operations"][0])
    assert change_set["operations"][-1]["path"] == "protonotary.lock"

    code, out, _ = cli("proposals")
    assert code == 0
    pid, _created, state, summary = out.strip().split("\t")
    assert (pid, state) == (proposal, "ready") and summary.startswith("build: ")

    code, out, _ = cli("apply")
    assert code == 0
    assert out.splitlines()[-1] == "updated\tprotonotary.lock"
    assert {line.split("\t")[0] for line in out.splitlines()[:-1]} == {"new"}
    assert pending(project_dir) == []
    begin = next(iter(journals(project_dir / STATE).values()))[0]
    assert begin["proposal"] == proposal and begin["command"] == f"apply {proposal}"
    assert cli("build", "--check")[0] == 0


def test_propose_with_nothing_to_change(project_dir: Path, cli) -> None:
    cli("build")
    code, out, err = cli("propose")
    assert (code, out) == (0, "") and "no proposal staged" in err
    assert pending(project_dir) == []


def test_apply_matches_build(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    cli("apply", proposal)
    applied = tree(project_dir)
    for path in project_dir.iterdir():
        if path.name not in ("protonotary.yaml", "pyproject.toml", STATE):
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    cli("build")
    assert tree(project_dir) == applied


def test_build_report_names_its_transaction(project_dir: Path) -> None:
    report = ops.build(Project.load(None))
    assert report.transaction is not None
    assert list(journals(project_dir / STATE)) == [report.transaction]
    assert ops.build(Project.load(None)).transaction is None


# Stale proposals and the warnings of build


def test_build_warns_and_makes_proposals_stale(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    code, _, err = cli("build", "--check")
    assert code == 3
    assert f"1 proposal(s) pending: {proposal} (ready)" in err
    assert f"would make proposal {proposal} stale" in err
    code, _, err = cli("build")
    assert code == 0 and f"made proposal {proposal} stale" in err
    code, out, _ = cli("proposals")
    assert out.split("\t")[2] == "stale"
    code, _, err = cli("build")
    assert f"{proposal} (stale)" in err and "made proposal" not in err
    before = tree(project_dir)
    code, _, err = cli("apply", proposal)
    assert code == ExitCode.BLOCKED and "is stale" in err
    assert tree(project_dir) == before and pending(project_dir) == [proposal]
    assert cli("apply", "--check", proposal)[0] == ExitCode.BLOCKED


def test_apply_check_writes_nothing(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    before = tree(project_dir)
    code, out, _ = cli("apply", "--check")
    assert code == 3 and out.splitlines()[-1] == "stale\tprotonotary.lock"
    assert tree(project_dir) == before and pending(project_dir) == [proposal]


@pytest.mark.usefixtures("project_dir")
def test_apply_needs_exactly_one_pending(cli) -> None:
    code, _, err = cli("apply")
    assert code == 1 and "none is pending" in err
    first = cli("propose")[1].strip()
    second = cli("propose")[1].strip()
    code, _, err = cli("apply")
    assert code == 1 and first in err and second in err


@pytest.mark.usefixtures("project_dir")
@pytest.mark.parametrize("name", ["20260101T000000Z-abcdef", "../tx", "nonsense"])
def test_unknown_proposal_ids(cli, name: str) -> None:
    for args in (("apply", name), ("proposals", "--show", name)):
        code, _, err = cli(*args)
        assert code == 1, args
        assert "proposal" in err
    assert cli("proposals", "--discard", name)[0] == 1


def test_discard(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    code, out, _ = cli("proposals", "--discard", proposal, "--check")
    assert (code, out) == (3, f"discarded\t{proposal}\n")
    assert pending(project_dir) == [proposal]
    code, out, _ = cli("proposals", "--discard", proposal)
    assert (code, out) == (0, f"discarded\t{proposal}\n")
    assert pending(project_dir) == []
    assert cli("proposals", "--check")[0] == 1
    assert cli("proposals", "--show", proposal, "--discard", proposal)[0] == 1


@pytest.mark.usefixtures("project_dir")
def test_show_prints_a_unified_diff(cli) -> None:
    proposal = cli("propose")[1].strip()
    code, out, _ = cli("proposals", "--show", proposal)
    assert code == 0
    assert "--- /dev/null\n+++ b/protonotary.lock\n" in out
    detail = ops.show_proposal(Project.load(None), proposal)
    assert detail.id == proposal and not detail.stale
    assert [d.path for d in detail.diffs] == [o.path for o in detail.operations]


def test_damaged_change_set_is_refused(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    folder = project_dir / STATE / "proposals" / proposal
    staged = next(p for p in (folder / "files").rglob("*") if p.is_file())
    staged.write_text("tampered", encoding="utf-8")
    code, _, err = cli("apply", proposal)
    assert code == 1 and "damaged" in err and "--discard" in err
    (folder / CHANGE_SET_NAME).write_text("{", encoding="utf-8")
    code, _, err = cli("proposals")
    assert code == 1 and "damaged" in err
    assert cli("proposals", "--discard", proposal)[0] == 0


def test_unfinished_staging_is_not_listed(project_dir: Path, cli) -> None:
    folder = project_dir / STATE / "proposals" / "20260101T000000Z-abcdef"
    (folder / "files").mkdir(parents=True)
    (folder / "files" / "x").write_text("x", encoding="utf-8")
    assert cli("proposals") == (0, "", "")
    assert cli("proposals", "--discard", folder.name)[0] == 0
    assert not folder.exists()


def test_proposals_refuse_while_a_journal_is_incomplete(project_dir: Path, cli) -> None:
    proposal = cli("propose")[1].strip()
    tx = project_dir / STATE / "tx" / "20260101T000000Z-000000"
    tx.mkdir(parents=True)
    (tx / "journal.ndjson").write_text('{"event": "begin", "ops": []}\n')
    assert cli("propose")[0] == ExitCode.BLOCKED
    assert cli("apply", proposal)[0] == ExitCode.BLOCKED
    assert cli("apply", "--check", proposal)[0] == ExitCode.BLOCKED
    code, out, err = cli("proposals")
    assert code == 0 and proposal in out and "recover" in err


def test_staging_failure_leaves_nothing(tmp_path: Path) -> None:
    old, changes, _ = five_files(tmp_path)
    for step in (1, 3):
        store = MemoryStore(old)
        proposals = Proposals(
            Pipeline(tmp_path, tmp_path / STATE, FailingStore(store, step, "write"))
        )
        with pytest.raises(WriteFailed, match="nothing was staged"):
            proposals.stage(changes, source="cli", command="t", summary="s")
        plain = Proposals(Pipeline(tmp_path, tmp_path / STATE, store))
        assert plain.ids() == []
        assert not store.names(plain.folder), step


# Apply from a proposal under failure (0.1.0:S0012, "Test seams")


def staged_proposal(root: Path, store: MemoryStore) -> str:
    _, changes, _ = five_files(root)
    proposal = Proposals(Pipeline(root, root / STATE, store)).stage(
        changes, source="cli", command="t", summary="five files"
    )
    assert proposal is not None
    return proposal.id


def test_failure_at_every_step_of_apply_from_a_proposal(tmp_path: Path) -> None:
    """A failure at any step leaves the old tree with the proposal still ready, or the new
    tree; after a failed clean-up, `recover` finishes it and removes the proposal."""
    old, _, new = five_files(tmp_path)
    counting = FailingStore(MemoryStore(old))
    proposal = staged_proposal(tmp_path, counting.inner)  # type: ignore[arg-type]
    plain = Proposals(Pipeline(tmp_path, tmp_path / STATE, counting))
    plain.apply(plain.load(proposal), command="t")
    steps = counting.count
    assert steps > 20
    outcomes = set()
    for step in range(1, steps + 1):
        store = MemoryStore(old)
        proposal = staged_proposal(tmp_path, store)
        failing = Proposals(
            Pipeline(tmp_path, tmp_path / STATE, FailingStore(store, step))
        )
        with pytest.raises((WriteFailed, ConfigError)) as failure:
            failing.apply(failing.load(proposal), command="t")
        message = str(failure.value)
        files = project_files(store, tmp_path)
        good = Proposals(Pipeline(tmp_path, tmp_path / STATE, store))
        if files == old:
            outcome = "old"
            assert good.ids() == [proposal], (step, message)
            assert good.state(good.load(proposal)) == "ready", step
            assert not good.pipeline.incomplete(), (step, message)
        else:
            assert files == new, (step, message)
            states = [item.state for item in good.pipeline.incomplete()]
            if states:
                outcome = "new, committed"
                assert states == ["committed"], (step, message)
                dead_lock(store, good.pipeline, gone_pid())
                recover(good.pipeline)
            else:
                outcome = "new"
            assert good.ids() == [], (step, message)
            assert not good.pipeline.incomplete(), step
        outcomes.add(outcome)
    assert outcomes == {"old", "new", "new, committed"}


def test_crash_at_every_step_of_apply_then_recover(tmp_path: Path) -> None:
    old, _, new = five_files(tmp_path)
    counting = FailingStore(MemoryStore(old))
    proposal = staged_proposal(tmp_path, counting.inner)  # type: ignore[arg-type]
    plain = Proposals(Pipeline(tmp_path, tmp_path / STATE, counting))
    plain.apply(plain.load(proposal), command="t")
    ended = gone_pid()
    outcomes = set()
    for step in range(1, counting.count + 1):
        store = MemoryStore(old)
        proposal = staged_proposal(tmp_path, store)
        failing = FailingStore(store, step, error=Crash, dies=True)
        crashing = Proposals(Pipeline(tmp_path, tmp_path / STATE, failing))
        with pytest.raises(Crash):
            crashing.apply(crashing.load(proposal), command="t")
        good = Proposals(Pipeline(tmp_path, tmp_path / STATE, store))
        dead_lock(store, good.pipeline, ended)
        result = recover(good.pipeline)
        assert not result.failed and not result.kept, step
        files = project_files(store, tmp_path)
        assert files in (old, new), step
        if files == old:
            assert good.ids() == [proposal], step
            assert good.state(good.load(proposal)) == "ready", step
        else:
            assert good.ids() == [], step
        outcomes.add(files == new)
    assert outcomes == {True, False}


# Data write-back


KIND_FILE_CONFIG = {
    "_api": {"protonotary": {"version": "0.3.0", "kind": "project_records"}},
    "config": {
        "protonotary": {"kinds": {"decisions": {"data": "data/decisions.yaml"}}}
    },
}

DECISIONS = """\
# Decisions: comments stay.
core:
  title: Decision Core
  id: D0000
  uuid: 2a0e6c1d-5b4f-4c3a-9e8d-7f6a5b4c3d2e
  description: The core.
  author: team
  state: accepted
  revisions:
    - version: "1.0.0"
      date: 2026-10-26
      description: Initial record.
  introduction: Intro.
  rule_sets:
    - scope: 'Scope:'
      rules: [Rule.]
records:
  # the first decision
  - title: First Decision
    id: D0001
    uuid: 3b1f7d2e-6c5a-4d4b-8f9e-8a7b6c5d4e3f
    description: "First."  # quoted on purpose
    author: team
    state: accepted
    revisions:
      - version: "1.0.0"
        date: 2026-10-26
        description: Initial record.
    context: Background.
    decision: [Do it.]
    consequences: [Fine.]
  - title: Third Decision
    id: D0003
    uuid: 4c2a8e3f-7d6b-4e5c-9a0f-9b8c7d6e5f4a
    description: Third.
    author: team
    state: accepted
    revisions:
      - version: "1.0.0"
        date: 2026-10-26
        description: Initial record.
    context: Background.
    decision: [Do it.]
    consequences: [Fine.]
"""


@pytest.fixture(name="kind_project")
def fixture_kind_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")
    (tmp_path / "protonotary.yaml").write_text(dump(KIND_FILE_CONFIG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "decisions.yaml").write_text(DECISIONS, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_new_record_goes_in_id_order(kind_project: Path, cli) -> None:
    assert cli("build")[0] == 0
    source = write_input(kind_project / "d2.yaml", decision("D0002", title="Second"))
    code, out, err = cli("propose", "adr", str(source))
    assert code == 0, err
    assert "add D0002 (decisions)" in err and "warning" not in err
    data = kind_project / "data" / "decisions.yaml"
    assert data.read_text(encoding="utf-8") == DECISIONS  # staged only
    assert cli("apply", out.strip())[0] == 0
    text = data.read_text(encoding="utf-8")
    first, second, third = (text.index(f"id: D000{i}") for i in (1, 2, 3))
    assert first < second < third
    assert text.startswith(
        DECISIONS.split("  - title: Third", maxsplit=1)[0]
    )  # unchanged before
    assert text.endswith(DECISIONS.split("  - title: Third Decision\n")[1])
    # model order; the `uuid` the proposal gave it right after the ID
    assert re.search(
        r"  - id: D0002\n    uuid: [0-9a-f-]{36}\n    title: Second\n", text
    )
    assert (kind_project / "arch" / "decisions" / "D0002-second.md").is_file()
    assert cli("build", "--check")[0] == 0


def test_changed_record_keeps_comments_and_quotes(kind_project: Path, cli) -> None:
    cli("build")
    changed = decision("D0001", title="First Decision", description="First.")
    changed.update(
        author="team", state="accepted", decision=["Do it now."], consequences=["Fine."]
    )
    changed["revisions"] = [
        {"version": "1.0.0", "date": "2026-10-26", "description": "Initial record."}
    ]
    source = write_input(kind_project / "d1.yaml", changed)
    code, out, err = cli("propose", "decisions", str(source))
    assert code == 0, err
    assert "replace D0001" in err
    cli("apply", out.strip())
    text = (kind_project / "data" / "decisions.yaml").read_text(encoding="utf-8")
    removed, added = line_changes(DECISIONS, text)
    assert removed == ["    decision: [Do it.]"]
    # `model_save` keeps the derived values (short title, date), in model order
    assert added == [
        "    short_title: First Decision",
        "    date: '2026-10-26'",
        "    decision: [Do it now.]",
    ]
    assert cli("build", "--check")[0] == 0


def test_core_record_is_replaced(kind_project: Path, cli) -> None:
    cli("build")
    core = valid(models.DecisionCore, id="D0000", introduction="New intro.")
    source = write_input(kind_project / "core.yaml", core)
    code, out, err = cli("propose", "adr-core", str(source))
    assert code == 0 and "replace core D0000" in err
    cli("apply", out.strip())
    text = (kind_project / "data" / "decisions.yaml").read_text(encoding="utf-8")
    assert "introduction: New intro." in text and "# the first decision" in text
    assert cli("build", "--check")[0] == 0


def test_crlf_data_file_keeps_crlf(kind_project: Path, cli) -> None:
    data = kind_project / "data" / "decisions.yaml"
    data.write_bytes(DECISIONS.replace("\n", "\r\n").encode())
    cli("build")
    source = write_input(kind_project / "d2.yaml", decision("D0002"))
    proposal = cli("propose", "adr", str(source))[1].strip()
    cli("apply", proposal)
    written = data.read_bytes()
    assert b"id: D0002" in written
    assert written.count(b"\n") == written.count(b"\r\n")


def test_new_record_creates_a_missing_kind_file(kind_project: Path, cli) -> None:
    (kind_project / "data" / "decisions.yaml").unlink()
    source = write_input(kind_project / "d5.yaml", decision("D0005"))
    code, _, err = cli("propose", "adr", str(source))
    assert code == ExitCode.INPUT and "core" in err  # a kind needs its core first
    core = write_input(
        kind_project / "core.yaml", valid(models.DecisionCore, id="D0000")
    )
    code, out, err = cli("propose", "adr-core", str(core))
    assert code == 0, err
    cli("apply", out.strip())
    text = (kind_project / "data" / "decisions.yaml").read_text(encoding="utf-8")
    assert text.startswith("core:\n  id: D0000\n")
    code, out, err = cli("propose", "adr", str(source))
    assert code == 0, err
    cli("apply", out.strip())
    text = (kind_project / "data" / "decisions.yaml").read_text(encoding="utf-8")
    assert "records:\n  - id: D0005\n" in text


def test_new_record_without_kind_file_goes_to_the_main_file(
    project_dir: Path, cli
) -> None:
    cli("build")
    source = write_input(project_dir / "d9.yaml", decision("D0009"))
    proposal = cli("propose", "adr", str(source))[1].strip()
    cli("apply", proposal)
    main = Project.load(None)
    assert "D0009" in main.records
    assert main.tree is not None
    assert main.tree.record_origins[("decisions", "D0009")] == "protonotary.yaml"


def test_invalid_record_is_refused(kind_project: Path, cli) -> None:
    source = write_input(kind_project / "bad.yaml", {"id": "D0002"})
    code, _, err = cli("propose", "adr", str(source))
    assert code == ExitCode.INPUT and "Invalid Decision input" in err
    dangling = write_input(
        kind_project / "dangling.yaml", decision("D0002", addresses=["R0042"])
    )
    code, _, err = cli("propose", "adr", str(dangling))
    assert code == ExitCode.INPUT and "names no record" in err
    assert pending(kind_project) == []


def test_propose_reads_stdin(kind_project: Path, cli) -> None:
    code, out, _ = cli("propose", "adr", "-", stdin=dump(decision("D0002")))
    assert code == 0 and pending(kind_project) == [out.strip()]


@pytest.mark.usefixtures("kind_project")
def test_propose_usage(cli) -> None:
    assert cli("propose", "adr")[0] == 1
    assert cli("propose", "adr", "x.yaml", "--delete", "D0001")[0] == 1
    assert cli("propose", "nosuchkind", "x.yaml")[0] == 1


def test_delete_record(kind_project: Path, cli) -> None:
    cli("build")
    code, out, err = cli("propose", "--delete", "D0003")
    assert code == 0 and "delete D0003 (decisions)" in err
    code, applied, _ = cli("apply", out.strip())
    assert code == 0
    assert "removed\tarch/decisions/D0003-third-decision.md" in applied
    text = (kind_project / "data" / "decisions.yaml").read_text(encoding="utf-8")
    assert text == DECISIONS.split("  - title: Third Decision\n", maxsplit=1)[0]
    assert cli("build", "--check")[0] == 0


def test_delete_refused_while_referenced(project_dir: Path, cli) -> None:
    cli("build")
    code, _, err = cli("propose", "--delete", "D0001")
    assert code == ExitCode.INPUT and "cannot be deleted" in err
    assert "R0001" in err and pending(project_dir) == []
    assert cli("propose", "--delete", "D0000")[0] == 1  # a core
    assert cli("propose", "--delete", "D0042")[0] == 1


def test_record_proposal_becomes_stale_when_its_data_changes(
    kind_project: Path, cli
) -> None:
    cli("build")
    source = write_input(kind_project / "d2.yaml", decision("D0002"))
    proposal = cli("propose", "adr", str(source))[1].strip()
    data = kind_project / "data" / "decisions.yaml"
    data.write_text(data.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    code, _, err = cli("apply", proposal)
    assert code == ExitCode.BLOCKED and "data/decisions.yaml" in err


def test_apply_reports_other_proposals_it_makes_stale(kind_project: Path, cli) -> None:
    cli("build")
    two = write_input(kind_project / "d2.yaml", decision("D0002"))
    four = write_input(kind_project / "d4.yaml", decision("D0004"))
    first = cli("propose", "adr", str(two))[1].strip()
    second = cli("propose", "adr", str(four))[1].strip()
    code, _, err = cli("apply", first)
    assert code == 0 and f"made proposal {second} stale" in err


def test_ops_return_results(kind_project: Path) -> None:
    project = Project.load(None)
    report = ops.propose_record(project, "adr", decision("D0002"), source="mcp:x")
    assert report.proposal is not None and report.proposal.source == "mcp:x"
    listed = ops.list_proposals(Project.load(None))
    assert [p.id for p in listed.proposals] == [report.proposal.id]
    assert listed.proposals[0].operations[0].path == "data/decisions.yaml"
    base = digest((kind_project / "data" / "decisions.yaml").read_bytes())
    assert listed.proposals[0].operations[0].base == base


def test_record_proposal_keeps_the_runs_overrides(kind_project: Path, cli) -> None:
    source = write_input(kind_project / "d2.yaml", decision("D0002"))
    code, out, err = cli("--set", "wrap_width=80", "propose", "adr", str(source))
    assert code == 0, err
    staged = (
        kind_project / STATE / "proposals" / out.strip() / "files" / "protonotary.lock"
    )
    assert json.loads(staged.read_text(encoding="utf-8"))["cli_overrides"] == {
        "wrap_width": 80
    }
