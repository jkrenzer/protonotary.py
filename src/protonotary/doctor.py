"""Health checks of a project that a build does not fail on, or fails on too late to explain.

Problems make `doctor` exit 1; notes are informational.
"""

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, get_args

from pydantic import BaseModel

from . import identity
from .api import MANIFEST_FILE
from .build import plan, untracked_by_kind
from .config import bootstrap
from .datatree import check_scoped
from .errors import ConfigError, InputError, ProtonotaryError
from .keys import ModuleKeys
from .lock import read_lock, read_lock_paths
from .paths import Location, RootOptions, confine, locate, relative
from .project import Project, configured_root_discovery
from .registry import Registry
from .write import Pipeline
from .write.journal import STATE_TEXT
from .write.recover import lock_verdict
from .yamlio import load as load_yaml

PYMARKDOWN_WIDTH = ("tool", "pymarkdown", "plugins", "md013", "line_length")


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    """Configuration problems: exit 1."""
    input_problems: list[str] = field(default_factory=list)
    """Record data problems, such as one-sided links: exit 2."""
    notes: list[str] = field(default_factory=list)


def diagnose(
    data_file: Path | None,
    keys: ModuleKeys | None = None,
    overrides: Mapping[str, Any] | None = None,
    root: RootOptions | None = None,
    loaded: Callable[[Project], None] | None = None,
) -> Report:
    """Run every check; load errors become problems instead of exceptions. `overrides` are
    the run's `--set` values, `root` its `--root` and `--root-discovery`, applied as for every
    other command; `loaded` is called with the project once it has loaded."""
    keys = keys or ModuleKeys()
    report = Report()
    try:
        location = locate(
            data_file,
            root,
            configured=lambda found: configured_root_discovery(
                load_yaml(found, error=ConfigError), keys
            ),
        )
    except ProtonotaryError as exc:
        report.problems.append(str(exc))
        return report
    found = location.data_file
    if found is None:
        report.problems.append(
            "No protonotary.yaml found; pass --data or set PROTONOTARY_DATA"
        )
        return report
    _note_root(location, report)
    _check_declared_providers(found, location.root, keys, report)
    if report.problems:
        return report
    try:
        project = Project.load(found, keys=keys, overrides=overrides, root=root)
    except InputError as exc:
        report.input_problems.append(str(exc))
        return report
    except ProtonotaryError as exc:
        report.problems.append(str(exc))
        return report
    if loaded is not None:
        loaded(project)
    _check_writes(project, report)
    _check_sections(project, report)
    _check_identity(project, report)
    _check_links(project, report)
    for kind, record_id, ref in project.historic_refs:
        report.notes.append(
            f"historic reference: {kind}.{record_id} refers to {ref}; the record set is "
            f"version {project.record_set_version or '(none set)'}"
        )
    missing_data = project.tree.missing_kind_data if project.tree is not None else {}
    for kind, name in sorted(missing_data.items()):
        # No data yet is information, not a degradation (0.1.0:D0019); builds keep its documents.
        report.notes.append(
            f"kinds.{kind}.data: {name} does not exist; the kind has no records and "
            "builds keep its existing documents"
        )
    scheme = project.version_scheme
    if scheme is not None and scheme.checks and project.record_set_version is None:
        report.notes.append(
            f"meta.{project.keys.meta}.version is not set although the versioning scheme is "
            f"{project.config.versioning.scheme}; records have no absolute IDs"
        )
    for missing in undescribed_fields(project.registry):
        report.notes.append(f"field without description: {missing}")
    _check_width(project, report)
    _check_outputs(project, report)
    for degradation in project.degradations:
        report.notes.append(
            f"degradation {degradation.code}: {degradation.subject}: "
            f"{degradation.message}"
        )
    return report


def _note_root(location: Location, report: Report) -> None:
    """The root and the rule that found it; under `data-file`, also the folder above that
    `repository` would take. Notes, never problems (0.1.0:D0062)."""
    report.notes.append(location.describe())
    above = location.repository_above()
    if above is not None:
        marker = "pyproject.toml" if (above / "pyproject.toml").exists() else ".git"
        report.notes.append(
            f"{above} above the project root holds {marker}; root_discovery repository "
            "would make it the root"
        )


def _check_writes(project: Project, report: Report) -> None:
    """An incomplete journal is a problem; a held write lock is a note while its process
    runs on this host, else a problem (0.1.0:S0012)."""
    pipeline = Pipeline(project.root, project.state_dir)
    try:
        incomplete = pipeline.incomplete()
        holder = pipeline.holder()
    except OSError as exc:
        report.problems.append(f"state tree {project.config.state}: {exc}")
        return
    for item in incomplete:
        report.problems.append(
            f"transaction {item.tx} is {STATE_TEXT[item.state]}; writing commands are "
            "blocked until `protonotary recover` settles it"
        )
    if holder is None:
        return
    text = pipeline.held_text(holder)
    age = pipeline.store.age(pipeline.lock_path) if not holder else None
    if lock_verdict(holder, journal_open=bool(incomplete), age=age) == "live":
        report.notes.append(f"{text}, which is still running")
    else:
        report.problems.append(
            f"{text}, which is gone or runs elsewhere; `protonotary recover` removes it"
        )


def _check_declared_providers(
    found: Path, root: Path, keys: ModuleKeys, report: Report
) -> None:
    try:
        main = check_scoped(
            load_yaml(found, error=ConfigError), relative(root, found), keys
        )
        boot = bootstrap(main, keys, relative(root, found))
    except ProtonotaryError as exc:
        report.problems.append(str(exc))
        return
    for entry in boot.providers:
        try:
            folder = confine(root, entry.path, setting=f"providers[{entry.name}].path")
        except ProtonotaryError as exc:
            report.problems.append(str(exc))
            continue
        if not (folder / MANIFEST_FILE).is_file():
            report.problems.append(
                f"provider {entry.name} is declared in config but {entry.path}/{MANIFEST_FILE} "
                "is missing"
            )


def _check_identity(project: Project, report: Report) -> None:
    """Each item without `uuid`, and each break of the identity the lock recorded, is a
    record-data problem (0.1.0:D0058, 0.1.0:D0060)."""
    for item in identity.missing(project):
        report.input_problems.append(f"no uuid: {item.label}; {identity.FILL_COMMANDS}")
    lock = read_lock(confine(project.root, project.config.lock, setting="lock"))
    for problem in identity.lock_problems(project, lock):
        report.input_problems.append(f"record identity changed: {problem[2:]}")


def _check_sections(project: Project, report: Report) -> None:
    assert project.tree is not None
    for name in sorted(set(project.tree.sections()) - set(project.registry.kinds)):
        report.notes.append(
            f"section {name} belongs to no registered kind; protonotary ignores it"
        )


def undescribed_fields(registry: Registry) -> list[str]:
    """Fields of every registered kind's models, nested models included, without a description.

    Field descriptions are what authors and agents read in `schema`, so every field should have one.
    """
    missing: list[str] = []
    seen: set[type] = set()

    def walk(model: type[BaseModel], where: str) -> None:
        if model in seen:
            return
        seen.add(model)
        for name, info in model.model_fields.items():
            if not info.description:
                missing.append(f"{where}.{name}")
            for nested in _models_in(info.annotation):
                walk(nested, f"{where}.{name}")

    for kind, spec in sorted(registry.kinds.items()):
        for part in ("records", "core_document"):
            model = spec.model if part == "records" else spec.core_model
            if model is not None:
                walk(model, f"{kind}.{model.__name__}")
    return missing


def _models_in(annotation: object) -> list[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return [annotation]
    return [m for arg in get_args(annotation) for m in _models_in(arg)]


def _current_id(project: Project, value: str) -> str | None:
    """The record a reference value points to now: bare or current absolute; else `None`."""
    kind_of = project.classify_ref(value)
    return (
        kind_of[0]
        if kind_of is not None and kind_of[2] in ("bare", "current")
        else None
    )


def _check_links(project: Project, report: Report) -> None:
    """One-sided links (a problem) and records nothing references (a note)."""
    referenced: set[str] = set()
    for record_id, (kind, record) in sorted(project.records.items()):
        refs = project.resolved_refs(record)
        referenced.update(refs)
        for ref_field, inverse in type(record).inverse_refs.items():
            for value in getattr(record, ref_field, None) or []:
                target_id = _current_id(project, value)
                if target_id is None or target_id not in project.records:
                    continue
                target = project.records[target_id][1]
                if inverse not in type(target).model_fields:
                    continue
                listed = {
                    _current_id(project, v) for v in getattr(target, inverse) or []
                }
                if record_id not in listed:
                    report.input_problems.append(
                        f"one-sided link: {kind}.{record_id}.{ref_field} lists {target_id}, but "
                        f"{target_id}.{inverse} does not list {record_id}"
                    )
    cores = {
        section.core.id
        for section in project.sections.values()
        if section.core is not None
    }
    for record_id, (kind, _) in sorted(project.records.items()):
        if record_id not in referenced and record_id not in cores:
            report.notes.append(
                f"unreferenced: {kind}.{record_id} is referenced by no record"
            )


def _check_width(project: Project, report: Report) -> None:
    pyproject = project.root / "pyproject.toml"
    if not pyproject.is_file():
        return
    try:
        node = tomllib.loads(pyproject.read_text("utf-8"))
    except (OSError, ValueError) as exc:  # TOMLDecodeError, UnicodeDecodeError
        report.notes.append(f"pyproject.toml not readable: {exc}")
        return
    for key in PYMARKDOWN_WIDTH:
        if not isinstance(node, dict) or key not in node:
            return
        node = node[key]
    if node != project.config.wrap_width:
        report.problems.append(
            f"wrap_width is {project.config.wrap_width}, but [tool.pymarkdown] "
            f"plugins.md013.line_length is {node}; rendered documents would fail that lint"
        )


def _check_outputs(project: Project, report: Report) -> None:
    try:
        built = plan(project)
    except ConfigError as exc:  # e.g. a lock path that is also a data file
        report.problems.append(str(exc))
        return
    planned = {d.rel for d in built.documents}
    lock = read_lock(built.lock_path)
    stale = read_lock_paths(built.lock_path) if lock is None else set()
    if lock is None:
        report.notes.append("no usable lock; the next build renders everything")
    lock_paths = set(lock.documents) if lock is not None else stale
    for rel in sorted(lock_paths - planned):
        report.notes.append(f"orphan: {rel} is in the lock but no record produces it")
    missing_data = project.tree.missing_kind_data if project.tree is not None else {}
    for kind, rel in untracked_by_kind(project, planned | lock_paths):
        if kind in missing_data:
            # Its kind has no data file: kept and listed, never a problem (0.1.0:D0019).
            report.notes.append(
                f"kept: {rel} is a document of {kind}, whose data file "
                f"{missing_data[kind]} does not exist"
            )
            continue
        # A stale document protonotary no longer knows; a problem to act on (exit 1, 0.1.0:D0035).
        report.problems.append(
            f"untracked: {rel} is named like a document of its folder, but no record "
            "produces it and no lock lists it; delete it or restore its record"
        )
