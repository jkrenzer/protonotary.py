"""Packaging checks."""

import importlib.metadata
import importlib.resources

from typer.testing import CliRunner

import protonotary
from protonotary.cli import app


def test_package_imports() -> None:
    """The package imports in the configured src layout."""
    assert protonotary.__name__ == "protonotary"


def test_version_matches_metadata() -> None:
    assert protonotary.__version__ == importlib.metadata.version("protonotary")


def test_builtin_providers_are_packaged() -> None:
    for name in ("core", "jkrenzer"):
        provider = importlib.resources.files("protonotary") / "builtin" / name
        assert (provider / "protonotary-provider.yaml").is_file()
    templates = (
        importlib.resources.files("protonotary") / "builtin" / "jkrenzer" / "templates"
    )
    assert (templates / "decision.md.j2").is_file()


def test_cli_version_exits_successfully() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == protonotary.__version__
