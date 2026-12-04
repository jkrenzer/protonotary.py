"""Record identity: every record's `uuid` (0.1.0:D0057, 0.1.0:D0058, 0.1.0:D0059, 0.1.0:D0060)."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from protonotary.api import UUID_PATTERN, Model
from protonotary.builtin.jkrenzer.models import Decision
from protonotary.identity import new_uuid
from protonotary.lock import LOCK_API_VERSION
from protonotary.yamlio import load

from .conftest import edit, record

UPPER = "0B7C2F4E-9D1A-4C3B-8E5F-6A7B8C9D0E1F"
V1 = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
V7 = "01890a5d-ac96-774b-bcce-b302099a8057"


def _drop_uuids(data: dict[str, Any]) -> None:
    for kind in ("decisions", "requirements", "specifications"):
        data[kind]["core"].pop("uuid", None)
        for item in data[kind]["records"]:
            item.pop("uuid", None)


def _uuids(path: Path) -> dict[str, str]:
    data = load(path)
    found = {}
    for kind in ("decisions", "requirements", "specifications"):
        for item in [data[kind]["core"], *data[kind]["records"]]:
            if "uuid" in item:
                found[item["id"]] = item["uuid"]
    return found


def _lock(project_dir: Path) -> dict[str, Any]:
    return json.loads((project_dir / "protonotary.lock").read_text("utf-8"))


def _decision(**extra: Any) -> dict[str, Any]:
    return {
        "title": "Use Plain Text",
        "id": "D0009",
        "description": "Plain text.",
        "author": "a",
        "state": "accepted",
        "revisions": [
            {"version": "1.0.0", "date": "2026-10-01", "description": "Initial."}
        ],
        "context": "Some context.",
        "decision": ["Use plain text."],
        "consequences": ["Plain text everywhere."],
        **extra,
    }


# The field


def test_uuid_is_on_every_record_base_model() -> None:
    assert "uuid" in dict(Model.model_fields)
    assert "uuid" in dict(Decision.model_fields)
    assert UUID_PATTERN.fullmatch(new_uuid())
    assert new_uuid()[14] == "4"  # version 4


@pytest.mark.parametrize("value", [V1, V7, "00000000-0000-0000-0000-000000000000"])
def test_any_uuid_version_is_accepted(value: str) -> None:
    assert Decision.model_validate(_decision(uuid=value)).uuid == value


@pytest.mark.parametrize(
    "value", [UPPER, "{" + V1 + "}", "urn:uuid:" + V1, V1.replace("-", ""), "D0001"]
)
def test_other_spellings_fail_validation(cli, project_dir: Path, value: str) -> None:
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(_decision(uuid=value)), encoding="utf-8")
    code, _, err = cli("render", "decisions", str(source))
    assert code == 2 and "canonical form" in err


@pytest.mark.usefixtures("project_dir")
def test_schema_names_the_uuid_format(cli) -> None:
    code, out, _ = cli("schema", "decisions")
    field = json.loads(out)["properties"]["uuid"]
    assert code == 0 and "never change" in json.dumps(field).lower()
    assert '"format": "uuid"' in json.dumps(field)


def test_render_takes_a_record_without_uuid(cli, project_dir: Path) -> None:
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(_decision()), encoding="utf-8")
    code, out, _ = cli("render", "decisions", str(source))
    assert code == 0 and "\nuuid:" not in out
    source.write_text(json.dumps(_decision(uuid=V1)), encoding="utf-8")
    code, out, _ = cli("render", "decisions", str(source))
    assert code == 0 and f"\nuuid: {V1}\n" in out


def test_render_result_and_hash_carry_uuid(cli, project_dir: Path) -> None:
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(_decision(uuid=V1)), encoding="utf-8")
    code, out, _ = cli("--json-output", "render", "decisions", str(source))
    assert code == 0 and json.loads(out)["result"]["uuid"] == V1
    uuid = _uuids(project_dir / "protonotary.yaml")["D0001"]
    code, out, _ = cli("--json-output", "hash", "D0001")
    assert json.loads(out)["result"]["hashes"][0]["uuid"] == uuid
    code, out, _ = cli("hash", uuid)
    assert code == 0 and out.startswith("D0001\t")


def test_declarative_kind_cannot_declare_uuid(tmp_path: Path) -> None:
    from protonotary.api import FieldDecl  # pylint: disable=import-outside-toplevel
    from protonotary.errors import (  # pylint: disable=import-outside-toplevel
        ConfigError,
    )
    from protonotary.providers import (  # pylint: disable=import-outside-toplevel
        declarative_model,
    )

    with pytest.raises(ConfigError, match="fields.uuid"):
        declarative_model("thing", {"uuid": FieldDecl(type="str")}, Model, "kind thing")
    del tmp_path


# Filling in


def test_build_fills_in_missing_uuids_and_adds_only_them(
    cli, project_dir: Path
) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, _drop_uuids)  # a file the YAML round trip keeps as it is
    stripped = data_file.read_text("utf-8")
    code, _, err = cli("build")
    assert code == 0, err
    assert "gave 7 item(s) a uuid, written into protonotary.yaml" in err
    assert "data_reformatted" not in err and "round trip" not in err
    after = data_file.read_text("utf-8")
    added = [line for line in after.splitlines() if line not in stripped.splitlines()]
    assert len(added) == 7 and all("uuid: " in line for line in added)
    uuids = _uuids(data_file)
    assert len(set(uuids.values())) == 7
    assert all(value[14] == "4" for value in uuids.values())
    entries = _lock(project_dir)["documents"]
    assert {e["id"]: e["uuid"] for e in entries.values()} == uuids
    document = (project_dir / "arch/decisions/D0001-yaml-storage.md").read_text("utf-8")
    assert f"\nid: D0001\nuuid: {uuids['D0001']}\naddresses:" in document
    assert cli("build", "--check")[0] == 0
    assert cli("doctor")[0] == 0


@pytest.mark.parametrize(
    "options", [["--check"], ["--strict"], ["--check", "--strict"]]
)
def test_check_and_strict_refuse_missing_uuids(
    cli, project_dir: Path, options: list[str]
) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, _drop_uuids)
    before = data_file.read_bytes()
    code, out, err = cli("build", *options)
    assert code == 2 and out == ""
    assert "7 item(s) have no uuid: decisions.D0000, decisions.D0001" in err
    assert f"build {' '.join(options)} expects complete data" in err
    assert "`protonotary propose` and `protonotary apply`" in err
    assert "`protonotary build`" in err
    assert data_file.read_bytes() == before
    assert not (project_dir / "protonotary.lock").exists()


def test_missing_message_names_ten_and_counts(cli, project_dir: Path) -> None:
    def many(data: dict[str, Any]) -> None:
        _drop_uuids(data)
        template = record(data, "decisions", "D0002")
        for number in range(3, 12):
            data["decisions"]["records"].append(
                {**template, "id": f"D{number:04d}", "title": f"Decision {number}"}
            )

    edit(project_dir / "protonotary.yaml", many)
    code, _, err = cli("build", "--check")
    assert code == 2 and "16 item(s) have no uuid" in err
    assert "and 6 more" in err and "D0011" not in err


def test_doctor_reports_each_item_without_uuid(cli, project_dir: Path) -> None:
    edit(project_dir / "protonotary.yaml", _drop_uuids)
    code, out, _ = cli("doctor")
    assert code == 2
    assert out.count("problem: no uuid: ") == 7
    assert "problem: no uuid: requirements.R0001;" in out


def test_propose_fills_in_and_apply_writes(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, _drop_uuids)
    before = data_file.read_bytes()
    code, out, err = cli("propose")
    assert code == 0 and "7 uuid(s) filled in" in err
    assert data_file.read_bytes() == before  # staged, not written
    proposal = out.strip()
    code, out, _ = cli("proposals", "--show", proposal)
    assert "+    uuid: " in out
    assert cli("apply", proposal)[0] == 0
    assert len(_uuids(data_file)) == 7
    assert cli("build", "--check")[0] == 0


def test_propose_record_fills_in_a_new_record(cli, project_dir: Path) -> None:
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(_decision()), encoding="utf-8")
    code, out, _ = cli("propose", "decisions", str(source))
    assert code == 0
    assert cli("apply", out.strip())[0] == 0
    uuids = _uuids(project_dir / "protonotary.yaml")
    assert UUID_PATTERN.fullmatch(uuids["D0009"])
    assert cli("build", "--check")[0] == 0


def test_propose_record_replacing_keeps_the_uuid(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    old = _uuids(data_file)["D0001"]
    raw = record(load(data_file), "decisions", "D0001")
    raw.pop("uuid")
    raw["context"] = "Changed context."
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(raw, default=str), encoding="utf-8")
    assert cli("build")[0] == 0
    code, out, err = cli("propose", "decisions", str(source))
    assert code == 0, err
    assert cli("apply", out.strip())[0] == 0
    assert _uuids(data_file)["D0001"] == old


def test_propose_delete_fills_in_the_others(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, _drop_uuids)
    code, out, err = cli("propose", "--delete", "D0002")
    assert code == 0 and "6 uuid(s) filled in" in err
    assert cli("apply", out.strip())[0] == 0
    assert len(_uuids(data_file)) == 6


# The lock


def test_lock_carries_uuid_and_the_new_format(cli, project_dir: Path) -> None:
    assert cli("build")[0] == 0
    lock = _lock(project_dir)
    assert lock["_api"]["version"] == LOCK_API_VERSION == "0.3.0"
    assert all(UUID_PATTERN.fullmatch(e["uuid"]) for e in lock["documents"].values())


def test_changed_uuid_exits_2(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    assert cli("build")[0] == 0
    old = _uuids(data_file)["D0001"]
    edit(data_file, lambda d: record(d, "decisions", "D0001").update(uuid=V1))
    for args in (["build"], ["build", "--check"], ["propose"]):
        code, _, err = cli(*args)
        assert code == 2, args
        assert f"decisions.D0001 has uuid {V1}, but the lock knows it as {old}" in err
    code, out, _ = cli("doctor")
    assert code == 2 and "record identity changed: decisions.D0001" in out


def test_removed_uuid_exits_2_before_filling_in(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    assert cli("build")[0] == 0
    old = _uuids(data_file)["R0001"]
    edit(data_file, lambda d: record(d, "requirements", "R0001").pop("uuid"))
    before = data_file.read_bytes()
    code, _, err = cli("build")
    assert code == 2 and f"Restore `uuid: {old}`" in err
    assert data_file.read_bytes() == before


def test_deleted_and_added_again_with_a_new_uuid_fails(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    assert cli("build")[0] == 0
    edit(data_file, lambda d: record(d, "decisions", "D0002").update(uuid=new_uuid()))
    assert cli("build")[0] == 2


def test_proposed_record_with_another_uuid_fails(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    assert cli("build")[0] == 0
    raw = record(load(data_file), "decisions", "D0001")
    raw["uuid"] = V1
    source = project_dir / "d.yaml"
    source.write_text(json.dumps(raw, default=str), encoding="utf-8")
    code, _, err = cli("propose", "decisions", str(source))
    assert code == 2 and "but the lock knows it as" in err


def test_id_change_keeping_the_uuid_is_an_edit(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    assert cli("build")[0] == 0
    uuid = _uuids(data_file)["D0002"]
    edit(data_file, lambda d: record(d, "decisions", "D0002").update(id="D0007"))
    code, out, _ = cli("explain", "D0007")
    assert code == 0
    assert f"same item (uuid {uuid}) as D0002 in the lock" in out
    code, out, _ = cli("explain", "D0002")
    assert code == 0
    assert "in the lock only: no record produces it, so it is an orphan" in out
    assert f"same item (uuid {uuid}) is now D0007" in out
    code, out, _ = cli("build")
    assert code == 0
    assert (
        "removed\tarch/decisions/D0002-render-documents-without-network-access.md"
        in out
    )
    assert "new\tarch/decisions/D0007-render-documents-without-network-access.md" in out
    entries = _lock(project_dir)["documents"].values()
    assert {e["id"] for e in entries if e["uuid"] == uuid} == {"D0007"}


def test_explain_of_an_id_the_lock_does_not_know_exits_1(
    cli, project_dir: Path
) -> None:
    del project_dir
    assert cli("build")[0] == 0
    code, _, err = cli("explain", "D0099")
    assert code == 1 and "No document for D0099" in err


def test_shared_uuid_exits_2_across_kinds(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    uuid = _uuids(data_file)["D0001"]
    edit(data_file, lambda d: record(d, "requirements", "R0001").update(uuid=uuid))
    code, _, err = cli("build")
    assert code == 2
    assert f"uuid {uuid} is shared by decisions.D0001, requirements.R0001" in err


def test_without_a_lock_only_format_and_duplicates_count(
    cli, project_dir: Path
) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, lambda d: record(d, "decisions", "D0001").update(uuid=V1))
    assert cli("build")[0] == 0


# References


def test_reference_by_uuid_resolves(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    uuid = _uuids(data_file)["R0001"]
    edit(data_file, lambda d: record(d, "decisions", "D0001").update(addresses=[uuid]))
    code, _, err = cli("build")
    assert code == 0, err
    code, out, _ = cli("doctor")
    assert "one-sided" not in out


def test_dangling_uuid_reference_exits_2(cli, project_dir: Path) -> None:
    data_file = project_dir / "protonotary.yaml"
    edit(data_file, lambda d: record(d, "decisions", "D0001").update(addresses=[V1]))
    code, _, err = cli("build")
    assert code == 2 and f"reference {V1} names no record" in err


def test_ref_context_names_the_current_id(project_dir: Path) -> None:
    from protonotary.project import Project  # pylint: disable=import-outside-toplevel

    uuid = _uuids(project_dir / "protonotary.yaml")["R0001"]
    edit(
        project_dir / "protonotary.yaml",
        lambda d: record(d, "decisions", "D0001").update(addresses=[uuid]),
    )
    project = Project.load(project_dir / "protonotary.yaml")
    entry = project.ref_context(project.records["D0001"][1])["addresses"][0]
    assert entry["id"] == "R0001" and entry["ref"] == uuid
    assert project.resolve_id(uuid) == "R0001"


# Format versions (0.1.0:D0059, 0.1.0:D0060)


def test_former_data_version_exits_1(cli, project_dir: Path) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["_api"]["protonotary"].update(version="2.0.0"),
    )
    code, _, err = cli("build")
    assert code == 1
    assert '"0.3.0"' in err and "moved to major 0" in err


def test_other_data_version_exits_1_without_the_move_note(
    cli, project_dir: Path
) -> None:
    edit(
        project_dir / "protonotary.yaml",
        lambda d: d["_api"]["protonotary"].update(version="0.2.0"),
    )
    code, _, err = cli("build")
    assert code == 1 and '"0.3.0"' in err and "major 0" not in err


def test_former_manifest_version_exits_1() -> None:
    from protonotary.errors import (  # pylint: disable=import-outside-toplevel
        ConfigError,
    )
    from protonotary.providers import (  # pylint: disable=import-outside-toplevel
        validate_manifest,
    )

    data = {"_api": {"version": "1.0.0", "kind": "protonotary_provider"}, "name": "x"}
    with pytest.raises(ConfigError, match='"0.1.0"; the file formats moved to major 0'):
        validate_manifest(data, "x")
    data["_api"]["version"] = "0.1.0"
    assert validate_manifest(data, "x").api.version == "0.1.0"


def test_former_lock_is_ignored_and_rebuilt(cli, project_dir: Path) -> None:
    assert cli("build")[0] == 0
    lock_path = project_dir / "protonotary.lock"
    data = json.loads(lock_path.read_text("utf-8"))
    data["_api"]["version"] = "2.0.0"
    lock_path.write_text(json.dumps(data), encoding="utf-8")
    code, out, _ = cli("build")
    assert code == 0 and "updated\tprotonotary.lock" in out
    assert _lock(project_dir)["_api"]["version"] == "0.3.0"


def test_build_warns_when_the_data_file_is_reformatted(cli, project_dir: Path) -> None:
    # The sample writes some values in a form the YAML round trip does not keep.
    data_file = project_dir / "protonotary.yaml"
    text = data_file.read_text("utf-8")
    data_file.write_text(re.sub(r"\n *uuid: [0-9a-f-]{36}", "", text), encoding="utf-8")
    code, _, err = cli("build")
    assert code == 0
    assert "warning: protonotary.yaml does not survive the YAML round trip" in err
