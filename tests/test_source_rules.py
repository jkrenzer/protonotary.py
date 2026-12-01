"""Rules about protonotary's own source that a code review would otherwise have to catch."""

import re
from pathlib import Path

SOURCE = Path(__file__).parent.parent / "src" / "protonotary"
FILES = sorted(SOURCE.rglob("*.py"))


def matches(pattern: str) -> list[str]:
    regex = re.compile(pattern)
    return [
        f"{path.relative_to(SOURCE)}:{number}"
        for path in FILES
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1)
        if regex.search(line)
    ]


def test_no_path_resolution_from_own_location() -> None:
    """The project root never depends on where protonotary is installed."""
    assert not matches(r"__file__")


def test_module_key_is_never_compared_as_a_literal() -> None:
    """Compare against ModuleKeys, never the default string."""
    assert not matches(r"""[=!]=\s*["']protonotary["']|["']protonotary["']\s*[=!]=""")


def test_pyyaml_is_never_imported() -> None:
    """Decision 4: YAML goes through ruamel.yaml only."""
    assert not matches(r"^\s*(import yaml\b|from yaml\b)")


def test_output_paths_are_built_in_one_place() -> None:
    """Invariant: output_path_for is the only constructor of output paths. A model may name
    its own file (an index links records by file name), but only paths.py joins a folder.
    """
    callers = {hit.split(":")[0] for hit in matches(r"\.output_name\(")}
    assert callers <= {"paths.py", "builtin/jkrenzer/models.py"}, callers
    assert {hit.split(":")[0] for hit in matches(r"output_path_for\(")} <= {
        "paths.py",
        "project.py",
    }


def test_only_write_package_writes_files() -> None:
    """Invariant: one write path (0.1.0:D0023); every file operation that changes the tree is
    in the write package, and project files only through its store (0.1.0:S0012)."""
    writers = matches(
        r"\.write_(bytes|text)\(|\.unlink\(|os\.(replace|rename|open)\(|"
        r"shutil\.(rmtree|move|copy)|\.open\([\"'][wa]"
    )
    assert writers and all(hit.startswith("write/") for hit in writers), writers
    outside_store = [
        hit.split(":")[0] for hit in writers if not hit.startswith("write/store.py:")
    ]
    assert set(outside_store) == {"write/__init__.py"}, outside_store  # lint_copy only


def test_no_path_into_another_repository() -> None:
    """0.1.0:R0003.4: what protonotary ships (every schema it prints, its templates) names no
    path outside the project: no parent hop, no absolute path, no other repository. Nor the
    project's old name (spelt with a character class, so this file does not hold it)."""
    # pylint: disable=import-outside-toplevel
    from protonotary.api import ProviderManifest
    from protonotary.config import config_model
    from protonotary.lock import Lock
    from protonotary.providers import builtin_providers
    from protonotary.registry import Registry

    registry = Registry.build(builtin_providers())
    schemas = [
        config_model(registry).model_json_schema(),
        registry.root_model().model_json_schema(),
        ProviderManifest.model_json_schema(by_alias=True),
        Lock.model_json_schema(by_alias=True),
    ]
    for spec in registry.kinds.values():
        schemas.append(spec.model.model_json_schema())
        if spec.core_model is not None:
            schemas.append(spec.core_model.model_json_schema())
    texts = [repr(schema) for schema in schemas]
    for provider in registry.template_providers:
        texts += registry.provider_templates(provider).values()
    outside = re.compile(
        r"\.\./|(?<![\w.])/(home|workspaces|usr|tmp)/|[A-Za-z]:\\|re[a]gan|chancel[l]or",
        re.IGNORECASE,
    )
    assert not [m.group(0) for text in texts for m in outside.finditer(text)]
