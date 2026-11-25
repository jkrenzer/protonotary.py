"""The release version scheme in `pyproject.toml` (docs/developer/releasing.md).

bump-my-version raises the package version in PEP 440 spelling: final versions and the
pre-release stages a, b and rc. The tests read the bump-my-version configuration only;
`[tool.poetry]` and `[project]` may be rewritten by poetry-dynamic-versioning while a Poetry
command runs.
"""

from pathlib import Path

import pytest
from packaging.version import Version

bump = pytest.importorskip("bumpversion.bump")
config = pytest.importorskip("bumpversion.config")

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


@pytest.fixture(name="next_version", scope="module")
def fixture_next_version():
    """Return a function: (current version, part) -> the version bump-my-version gives."""
    settings = config.get_configuration(PYPROJECT)
    scheme = settings.version_config

    def next_version(current: str, part: str) -> str:
        return scheme.serialize(
            bump.get_next_version(scheme.parse(current), settings, part, None), {}
        )

    return next_version


@pytest.mark.parametrize(
    ("current", "part", "expected"),
    [
        ("0.1.0a1", "pre_n", "0.1.0a2"),
        ("0.1.0a2", "pre_l", "0.1.0b1"),
        ("0.1.0b1", "pre_n", "0.1.0b2"),
        ("0.1.0b2", "pre_l", "0.1.0rc1"),
        ("0.1.0rc1", "pre_l", "0.1.0"),
        ("0.1.0", "patch", "0.1.1"),
        ("0.1.0", "minor", "0.2.0"),
        ("0.1.0", "major", "1.0.0"),
        ("0.1.0rc1", "patch", "0.1.1"),
    ],
)
def test_bumps_follow_pep_440(
    next_version, current: str, part: str, expected: str
) -> None:
    result = next_version(current, part)
    assert result == expected
    assert str(Version(result)) == result  # already in PEP 440's normal form
    assert Version(result) > Version(current)


def test_a_final_version_has_no_next_stage(next_version) -> None:
    with pytest.raises(ValueError):
        next_version("0.1.0", "pre_l")
