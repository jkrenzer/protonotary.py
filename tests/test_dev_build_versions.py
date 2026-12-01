"""Versions of development builds in fingerprints and the lock (0.1.0:D0015, 0.1.0:D0017).

Dynamic versioning gives every commit its own version (`0.0.1.dev52+g1cee7aa`). Where a source
digest is recorded next to a version, the version counts by its release part only, so the lock
stays the same between two tagged releases; the digest catches every code change in between.
"""

from pathlib import Path

import pytest
import ruamel.yaml

from protonotary import codeload, hashing, providers
from protonotary.build import run
from protonotary.codeload import release_version
from protonotary.project import Project
from protonotary.providers import builtin_providers


@pytest.mark.parametrize(
    ("installed", "recorded"),
    [
        ("0.0.1.dev52+g1cee7aa", "0.0.1"),
        ("0.1.1.dev3", "0.1.1"),
        ("0.1.0a3.dev3+g9f2c1ab", "0.1.0a3"),
        ("0.1.0.post1.dev2", "0.1.0.post1"),
        ("1!2.0rc1+local.7", "1!2.0rc1"),
        ("0.1.0", "0.1.0"),
        ("0.1.0a2", "0.1.0a2"),
        ("not a version", "not a version"),
    ],
)
def test_release_version_drops_dev_and_local_segments(
    installed: str, recorded: str
) -> None:
    assert release_version(installed) == recorded


def test_editable_provider_records_the_release_part(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    builtin = builtin_providers()[1]
    monkeypatch.setattr(providers, "source_digest", lambda root: "c1:sha256:aaa")
    monkeypatch.setattr(
        providers, "distribution_info", lambda name: ("0.1.1.dev3+g9f2c1ab", True)
    )
    assert builtin.fingerprint({}) == "0.1.1 source c1:sha256:aaa"
    # Without a source digest, the full version is all that names the code: it stays.
    monkeypatch.setattr(
        providers, "distribution_info", lambda name: ("0.1.1.dev3+g9f2c1ab", False)
    )
    assert builtin.fingerprint({}) == "0.1.1.dev3+g9f2c1ab"


def test_editable_distribution_in_a_code_closure_records_the_release_part(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fingerprint(installed: str) -> str:
        monkeypatch.setattr(
            codeload, "distribution_info", lambda name: (installed, True)
        )
        codeload.reset_source_digests()
        return codeload.code_fingerprint(ruamel.yaml).value

    first = fingerprint("1.2.4.dev1+gaaaaaaa")
    assert fingerprint("1.2.4.dev2+gbbbbbbb") == first
    assert fingerprint("1.2.5.dev1+gaaaaaaa") != first


def test_renderer_version_is_the_release_part(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hashing, "version", lambda name: "0.0.1.dev52+g1cee7aa")
    assert hashing.renderer_version() == "0.0.1"


def test_released_renderer_is_fingerprinted_by_its_full_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A non-editable development build has no source digest; its version keeps naming it."""
    monkeypatch.setattr(providers, "distribution_info", lambda name: ("x", False))
    monkeypatch.setattr(hashing, "version", lambda name: "0.1.1.dev3+g9f2c1ab")
    first = hashing.renderer_fingerprint()
    monkeypatch.setattr(hashing, "version", lambda name: "0.1.1.dev4+g0000000")
    assert hashing.renderer_fingerprint() != first


def _commit(monkeypatch: pytest.MonkeyPatch, installed: str) -> None:
    """Pretend an editable install of protonotary at a development commit."""
    monkeypatch.setattr(providers, "distribution_info", lambda name: (installed, True))
    monkeypatch.setattr(hashing, "version", lambda name: installed)


@pytest.mark.usefixtures("project_dir")
def test_two_commits_apart_give_the_same_lock(
    project_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _commit(monkeypatch, "0.0.1.dev52+g1cee7aa")
    run(Project.load())
    lock = project_dir / "protonotary.lock"
    before = lock.read_bytes()
    assert b".dev52" not in before
    assert b"+g1cee7aa" not in before
    assert b'"renderer": "0.0.1"' in before
    _commit(monkeypatch, "0.0.1.dev53+gabcdef0")
    assert not run(Project.load(), check=True).drift
    run(Project.load())
    assert lock.read_bytes() == before
