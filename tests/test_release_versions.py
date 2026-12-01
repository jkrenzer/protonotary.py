"""The release version scheme in `pyproject.toml` (docs/developer/releasing.md).

`cz bump` (commitizen) raises the package version in PEP 440 spelling: final versions and the
pre-release stages a, b and rc, counted from 1. The tests read `[tool.commitizen]` only and
apply commitizen's own version scheme to it, as the release-* poe tasks call it.

commitizen is imported in a subprocess only: on import it reconfigures logging with
`disable_existing_loggers` (silencing protonotary's loggers for every later test) and lets
colorama wrap stdout and stderr.
"""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"

BUMPS = [
    ("0.0.0", "MINOR", "alpha", "0.1.0a1"),  # the first release
    ("0.1.0a1", "PATCH", "alpha", "0.1.0a2"),  # release-pre
    ("0.1.0a1", "MINOR", "alpha", "0.1.0a2"),
    ("0.1.0a2", "PATCH", "beta", "0.1.0b1"),  # release-stage
    ("0.1.0b1", "PATCH", "beta", "0.1.0b2"),
    ("0.1.0b2", "PATCH", "rc", "0.1.0rc1"),
    ("0.1.0rc1", "PATCH", None, "0.1.0"),
    ("0.1.0rc1", "MINOR", None, "0.1.0"),
    ("0.1.0", "PATCH", None, "0.1.1"),  # release
    ("0.1.0", "MINOR", None, "0.2.0"),
]

BUMP_SCRIPT = """
import json, sys
from commitizen.version_schemes import get_version_scheme
settings, bumps = json.load(sys.stdin)
scheme = get_version_scheme(settings)
print(json.dumps([
    str(scheme(current).bump(increment, prerelease=prerelease,
                             prerelease_offset=settings["prerelease_offset"]))
    for current, increment, prerelease in bumps
]))
"""


@pytest.fixture(name="settings", scope="module")
def fixture_settings() -> dict:
    with PYPROJECT.open("rb") as file:
        return tomllib.load(file)["tool"]["commitizen"]


@pytest.fixture(name="bumped", scope="module")
def fixture_bumped(settings: dict) -> list[str]:
    """The version commitizen gives for each case of BUMPS, computed in one subprocess."""
    found = subprocess.run(
        [sys.executable, "-c", "import commitizen"], capture_output=True, check=False
    )
    if found.returncode:
        pytest.skip("commitizen is not installed")
    result = subprocess.run(
        [sys.executable, "-c", BUMP_SCRIPT],
        input=json.dumps([settings, [case[:3] for case in BUMPS]]),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def test_versions_and_tags_are_pep_440(settings: dict) -> None:
    assert settings["version_scheme"] == "pep440"
    # Tags only: poetry-dynamic-versioning reads the same tags for every build.
    assert settings["version_provider"] == "scm"
    assert settings["tag_format"] == "v$version"


@pytest.mark.parametrize(
    "index", range(len(BUMPS)), ids=[f"{c[0]}-{c[3]}" for c in BUMPS]
)
def test_bumps_follow_pep_440(bumped: list[str], index: int) -> None:
    current, _, _, expected = BUMPS[index]
    result = bumped[index]
    assert result == expected
    assert str(Version(result)) == result  # already in PEP 440's normal form
    assert Version(result) > Version(current)


def test_breaking_changes_keep_major_version_zero(settings: dict) -> None:
    # Before 1.0.0 a breaking change raises the minor version (cz bump's MAJOR becomes MINOR).
    assert settings["major_version_zero"] is True
