"""Command line interface.

Every command returns a code from the exit-code table in `chancellor.errors` (0.1.0:D0010); the
table is printed in the help, and each command's help names the codes it can return.
Command-line misuse is a configuration error (1), so it cannot be mistaken for invalid
input (2).

stdout carries only a command's result, as `docs/user/cli.md` documents it per command, so
scripts can process it; progress, state, warnings and errors go to stderr.
"""

import json
import logging
import sys
import traceback
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import ValidationError

from . import __version__
from .api import LintContext, Linter, LintResult, ProviderManifest
from .build import explain as explain_record
from .build import run as run_build
from .config import config_model, parse_overrides
from .doctor import diagnose
from .errors import (
    EXIT_CODE_HELP,
    ChancellorError,
    ConfigError,
    ExitCode,
    InputError,
    ResultCode,
)
from .hashing import data_hash
from .lock import Lock, read_lock
from .paths import confine, inside, relative, template_suffix
from .project import Project, config_class
from .rendering import render_document
from .write import Pipeline, lint_copy
from .write.journal import STATE_TEXT
from .write.recover import Recovery
from .write.recover import recover as recover_writes
from .yamlio import parse as parse_yaml

EPILOG = "\b\nExit codes:\n" + EXIT_CODE_HELP

app = typer.Typer(
    name="chancellor",
    help=(
        "Generate documents from the project data tree: validate records against their "
        "models, render them with their kind's templates and keep them in step with the "
        "data, incrementally."
    ),
    epilog=EPILOG,
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode=None,
    pretty_exceptions_enable=False,
)

DataOption = Annotated[
    Path | None,
    typer.Option(
        "--data",
        help="Data file; default: $CHANCELLOR_DATA, else the nearest chancellor.yaml upwards.",
        show_default=False,
    ),
]


class SchemaTarget(StrEnum):
    """Schemas besides the record kinds."""

    CONFIG = "config"
    DATA = "data"
    PROVIDER = "provider"
    LOCK = "lock"


class _StderrHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Writes to whatever `sys.stderr` is when a record is emitted."""

    def __init__(self) -> None:
        super().__init__()

    @property  # type: ignore[override]
    def stream(self) -> Any:
        return sys.stderr

    @stream.setter
    def stream(self, value: Any) -> None:
        del value


def _show_on_stderr(name: str, level: int, form: str) -> None:
    """Show a logger's records on stderr from `level` up, also without `-v`."""
    target = logging.getLogger(name)
    if not any(isinstance(h, _StderrHandler) for h in target.handlers):
        handler = _StderrHandler()
        handler.setFormatter(logging.Formatter(form))
        target.addHandler(handler)
        target.propagate = False
    target.setLevel(level)


def _show_version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main_callback(
    ctx: typer.Context,
    data: DataOption = None,
    settings: Annotated[
        list[str] | None,
        typer.Option(
            "--set",
            metavar="KEY=VALUE",
            help=(
                "Override a setting below config/chancellor for this run, e.g. "
                "--set wrap_width=80; repeatable. The value is plain YAML. It enters the "
                "configuration digest, so a later --check without it reports drift."
            ),
        ),
    ] = None,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Log the load steps to stderr.")
    ] = False,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_show_version,
            is_eager=True,
            help="Show version and exit.",
        ),
    ] = False,
) -> None:
    """Chancellor: documents from the project data tree."""
    del version
    if verbose:
        logging.basicConfig(
            level=logging.DEBUG, stream=sys.stderr, format="%(name)s: %(message)s"
        )
    overrides = parse_overrides(settings or [])
    if overrides:
        _show_on_stderr("chancellor.overrides", logging.INFO, "%(name)s: %(message)s")
    _show_on_stderr("chancellor.references", logging.WARNING, "warning: %(message)s")
    ctx.obj = {"data": data, "overrides": overrides}


def _data(ctx: typer.Context) -> Path | None:
    return (ctx.obj or {}).get("data")


def _load(
    ctx: typer.Context, *, require_data: bool = True, reading: bool = True
) -> Project:
    """The project for a command, with the run's `--set` overrides applied. A `reading`
    command warns while an interrupted write awaits `recover` (0.1.0:S0012); writing
    commands refuse instead."""
    project = Project.load(
        _data(ctx),
        require_data=require_data,
        overrides=(ctx.obj or {}).get("overrides"),
    )
    if reading:
        _warn_if_interrupted(project)
    return project


def _warn_if_interrupted(project: Project) -> None:
    try:
        incomplete = Pipeline(project.root, project.state_dir).incomplete()
    except (OSError, ChancellorError):
        return  # a warning only; `doctor` and the writing commands report the cause
    for item in incomplete:
        typer.echo(
            f"warning: transaction {item.tx} is {STATE_TEXT[item.state]}; documents may "
            "mix old and new content. Run `chancellor recover`",
            err=True,
        )


def _read_input(source: Path) -> Any:
    if str(source) == "-":
        return parse_yaml(sys.stdin.read(), "stdin")
    try:
        text = source.read_text("utf-8")
    except OSError as exc:
        raise ConfigError(f"{source}: {exc.strerror or exc}") from exc
    return parse_yaml(text, str(source))


KindArgument = Annotated[
    str,
    typer.Argument(
        help="Kind or alias: decisions (adr), requirements (arr), specifications (asr), "
        "adr-core, arr-core, asr-core, or a provider's kind."
    ),
]
InputArgument = Annotated[
    Path,
    typer.Argument(
        metavar="INPUT", help="YAML mapping with the record; '-' reads stdin."
    ),
]


@dataclass(frozen=True)
class _Rendered:
    """One record's document, rendered in memory."""

    project: Project
    kind: str
    part: str
    record: Any
    text: str

    def lint(self) -> LintResult:
        """Run the configured linter on the document in a hidden temporary file beside the
        document's own path, so location-based linter configuration applies (0.1.0:R0018);
        the findings name the document, not the temporary file."""
        linter = _linter(self.project)
        root = self.project.root
        document = self.project.document_path(self.kind, self.record, self.part)
        with lint_copy(
            root, document, self.text.encode("utf-8"), avoid=self.project.state_dir
        ) as path:
            result = linter.lint([path], LintContext(root=root))
        output = result.output.replace(path.name, document.name)
        return LintResult(result.problems, output, result.returncode)


def _render(ctx: typer.Context, kind: str, source: Path) -> _Rendered:
    """Validate one record from `source` and render its document; nothing is written."""
    project = _load(ctx, require_data=False)
    spec, part = project.registry.lookup(kind)
    model = spec.model_for(part)
    raw = model.model_load(_read_input(source))
    try:
        record = model.model_validate(raw)
    except ValidationError as exc:
        raise InputError.from_validation(exc, model) from exc
    if part == "core_document":
        section = project.sections.get(spec.name)
        record = record.index_records(  # type: ignore[attr-defined]
            section.records if section else [],
            suffix=template_suffix(spec.templates.records),
        )
    text = render_document(
        record,
        spec.template(part),
        registry=project.registry,
        formatter=project.formatter(),
        context=project.format_context(),
        data_hash=data_hash(record),
        refs=project.ref_context(record),
        extras=project.template_extras(record),
    )
    return _Rendered(project, spec.name, part, record, text)


def _echo_raw(text: str, *, err: bool = False) -> None:
    """Print `text` as it is, ending it with a newline if it lacks one."""
    if text:
        typer.echo(text, nl=not text.endswith("\n"), err=err)


@app.command("render", epilog=EPILOG)
def render_command(
    ctx: typer.Context,
    kind: KindArgument,
    source: InputArgument,
    lint_document: Annotated[
        bool,
        typer.Option(
            "--lint",
            help="Print the document only if the configured linter finds nothing; "
            "otherwise print the findings to stderr and exit 5.",
        ),
    ] = False,
) -> None:
    """Validate one record and print its document to stdout; nothing is written.

    Without a data file the built-in defaults apply. A core document's index is generated
    from the project's records of that kind, if a project is found. With --lint, the
    configured linter checks the document in a hidden temporary file beside the document's
    path, removed afterwards, and stdout carries the document or nothing.

    Exit codes: 0 success, 1 configuration error (including no linter set under --lint),
    2 invalid input, 5 the linter reported problems, 6 internal error.
    """
    rendered = _render(ctx, kind, source)
    if lint_document:
        result = rendered.lint()
        _echo_raw(result.output, err=True)
        if result.problems:
            raise ResultCode(ExitCode.LINT)
    typer.echo(rendered.text, nl=False)


@app.command(epilog=EPILOG)
def lint(
    ctx: typer.Context,
    kind: Annotated[
        str | None,
        typer.Argument(
            metavar="KIND",
            show_default=False,
            help="Kind or alias, as for render; not with --files.",
        ),
    ] = None,
    source: Annotated[
        Path | None,
        typer.Argument(
            metavar="INPUT",
            show_default=False,
            help="YAML mapping with the record; '-' reads stdin; not with --files.",
        ),
    ] = None,
    files: Annotated[
        list[Path] | None,
        typer.Option(
            "--files",
            metavar="PATH",
            show_default=False,
            help="Lint these documents on disk instead; each must be a document of a kind, "
            "by the project's records or its lock. Repeatable; further paths may follow.",
        ),
    ] = None,
    more: Annotated[
        list[Path] | None,
        typer.Argument(metavar="PATH", hidden=True, show_default=False),
    ] = None,
) -> None:
    """Lint one record's document, rendered like render, or documents on disk with --files,
    and print the findings to stdout.

    Without --files, the record is validated and rendered as by render; the configured linter
    (config/chancellor/linter) checks the document in a hidden temporary file beside the
    document's path, removed afterwards; findings name the document. With --files PATH...,
    it checks those files where they are; each must be a document of one of the project's
    kinds, by its records or its lock. No document or lock is written.
    stdout carries the linter's output only when it reports problems; a clean run's output
    goes to stderr.

    Exit codes: 0 no problems, 1 configuration error (including no linter set, --files with
    KIND INPUT, or a path that is no document of a kind), 2 invalid input, 5 the linter
    reported problems, 6 internal error.
    """
    if files:
        project = _load(ctx)
        if kind in project.registry.names():
            raise ConfigError("lint takes KIND INPUT or --files PATH..., not both")
        # Click options take one value each, so further paths arrive as the positionals.
        rest = [Path(a) for a in (kind, source) if a is not None]
        result = _lint_files(project, [*files, *rest, *(more or [])])
    else:
        if kind is None or source is None or more:
            raise ConfigError("lint takes KIND INPUT, or --files PATH...")
        result = _render(ctx, kind, source).lint()
    _echo_raw(result.output, err=not result.problems)
    if result.problems:
        raise ResultCode(ExitCode.LINT)


def _document_kinds(project: Project) -> dict[Path, str]:
    """The kind of every document path the project knows, by its records, else by its lock."""
    found: dict[Path, str] = {}
    lock = read_lock(confine(project.root, project.config.lock, setting="lock"))
    if lock is not None:
        for rel, entry in lock.documents.items():
            path = inside(project.root, Path(rel))
            if path is not None:  # a damaged lock names nothing outside
                found[path] = entry.kind
    for kind, section in project.sections.items():
        for part, record in section.documents():
            found[project.document_path(kind, record, part).resolve()] = kind
    return found


def _lint_files(project: Project, paths: list[Path]) -> LintResult:
    """Run the configured linter on documents on disk (0.1.0:S0011); each path must be a
    document of a kind and a file. Nothing is written, nothing enters the lock."""
    kinds = _document_kinds(project)
    unknown = [str(p) for p in paths if p.resolve() not in kinds]
    if unknown:
        raise ConfigError(
            f"Not a document of any kind (by the records or the lock): {', '.join(unknown)}"
        )
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise ConfigError(f"No such file: {', '.join(missing)}")
    # Absolute, per the Linter contract: the paths came relative to the working directory,
    # the linter runs in the project root.
    unique = dict.fromkeys(p.resolve() for p in paths)
    return _linter(project).lint(list(unique), LintContext(root=project.root))


@app.command(epilog=EPILOG)
def schema(
    ctx: typer.Context,
    name: Annotated[
        str,
        typer.Argument(
            help="A kind or alias, or: config (merged configuration), data (the record "
            "sections), provider (a provider manifest), lock (the lock file)."
        ),
    ],
) -> None:
    """Print a JSON Schema, field descriptions included, for the resolved provider set.

    stdout carries the schema, as indented JSON.

    Exit codes: 0 success, 1 configuration error or unknown name, 6 internal error.
    """
    project = _load(ctx, require_data=False)
    if name == SchemaTarget.CONFIG:
        root = project.root_model.model if project.root_model else None
        base = config_class(root, project.keys)
        result = config_model(project.registry, base=base).model_json_schema()
    elif name == SchemaTarget.DATA:
        model = (
            project.root_model.model
            if project.root_model
            else project.registry.root_model()
        )
        result = model.model_json_schema()
    elif name == SchemaTarget.PROVIDER:
        result = ProviderManifest.model_json_schema(by_alias=True)
    elif name == SchemaTarget.LOCK:
        result = Lock.model_json_schema(by_alias=True)
    else:
        spec, part = project.registry.lookup(name)
        result = spec.model_for(part).model_json_schema()
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command("hash", epilog=EPILOG)
def hash_command(
    ctx: typer.Context,
    ids: Annotated[
        list[str] | None, typer.Argument(help="Record IDs; default: all.")
    ] = None,
) -> None:
    """Print the data hash of records, as written into their documents.

    stdout carries one line per record, `ID<TAB>hash`.

    Exit codes: 0 success, 1 configuration error or unknown ID, 2 invalid input,
    6 internal error.
    """
    project = _load(ctx)
    wanted = [project.resolve_id(i) for i in ids] if ids else sorted(project.records)
    unknown = [i for i in wanted if i not in project.records]
    if unknown:
        raise ConfigError(f"Unknown record IDs: {', '.join(unknown)}")
    for record_id in wanted:
        typer.echo(f"{record_id}\t{data_hash(project.records[record_id][1])}")


@app.command(epilog=EPILOG)
def build(
    ctx: typer.Context,
    check: Annotated[
        bool,
        typer.Option("--check", help="Write nothing; exit 3 if anything would change."),
    ] = False,
    strict: Annotated[
        bool, typer.Option("--strict", help="Exit 4 if the build has degradations.")
    ] = False,
    quiet: Annotated[
        bool, typer.Option("--quiet", "-q", help="List only documents that change.")
    ] = False,
) -> None:
    """Render every document whose inputs changed since the lock, and update the lock.

    Each document is listed as new, changed, modified (edited on disk), unchanged, removed
    (orphan deleted), orphan (kept: edited on disk, or listed only by an unusable lock) or
    untracked (kept: named like a document of its folder, known to no record or lock; a
    warning, not drift).

    Writes go through one journalled transaction; another writer or an interrupted earlier
    write blocks it before a byte is written.

    stdout carries one line per document, `status<TAB>path`, then `updated<TAB>path`
    (`stale<TAB>path` under --check) when the lock changes. Warnings about untracked files
    and degradations go to stderr.

    Exit codes: 0 success, 1 configuration error, 2 invalid input, 3 drift found by
    --check, 4 degradations under --strict, 6 internal error or I/O failure while writing,
    7 write blocked (also under --check while an interrupted write awaits `recover`).
    """
    project = _load(ctx, reading=False)
    result = run_build(project, check=check)
    for rel, status in result.statuses:
        if not (quiet and status == "unchanged"):
            typer.echo(f"{status}\t{rel}")
        if status == "untracked" and rel not in result.kept_for_missing_data:
            typer.echo(
                f"warning: {rel} is named like a document but no record produces it; "
                "kept (chancellor only deletes files it wrote)",
                err=True,
            )
    if result.lock_changed:
        typer.echo(f"{'stale' if check else 'updated'}\t{project.config.lock}")
    for degradation in result.degradations:
        typer.echo(
            f"degradation: {degradation.code}: {degradation.subject}: {degradation.message}",
            err=True,
        )
    if check and result.drift:
        raise ResultCode(ExitCode.DRIFT)
    if strict and result.degradations:
        raise ResultCode(ExitCode.DEGRADED)


@app.command(epilog=EPILOG)
def recover(
    ctx: typer.Context,
    check: Annotated[
        bool,
        typer.Option(
            "--check", help="Change nothing; exit 3 if recovery would do anything."
        ),
    ] = False,
    break_lock: Annotated[
        bool,
        typer.Option(
            "--break-lock",
            help="Also remove a write lock that names a running process, or a process on "
            "another host while a journal is open. Only when that process is known to be "
            "gone or to be no chancellor writer.",
        ),
    ] = False,
) -> None:
    """Settle write transactions that an interruption left incomplete, by rolling them back.

    Each file an interrupted transaction changed is put back from its backup, and a file it
    created is removed. A file changed since the transaction wrote it is kept, and its
    earlier content saved beside it as <name>.chancellor-backup (<name>.<transaction
    id>.chancellor-backup when that exists with other content). A journal with damaged lines
    is rolled back as far as its readable lines go; files it cannot account for are kept and
    named, and its journal stays incomplete. A transaction interrupted after its commit only
    has its clean-up finished. A write lock whose process is gone is removed. Nothing is
    rolled forward: run build again afterwards.

    stdout carries one line per file, `restored<TAB>path`, `removed<TAB>path` or
    `kept<TAB>path`, after `unlocked<TAB>path` when the write lock goes; the same lines under
    --check. A line per transaction goes to stderr.

    Exit codes: 0 success, also with nothing to do, 1 configuration error, a file kept or a
    roll-back failed (also under --check, when it would fail), 3 recovery to do under
    --check, 6 internal error or I/O failure, 7 write lock held by a running process, or from
    another host, without --break-lock.
    """
    project = _load(ctx, reading=False)
    pipeline = Pipeline(project.root, project.state_dir)
    result = recover_writes(pipeline, check=check, break_lock=break_lock)
    _report_recovery(result, relative(project.root, pipeline.lock_path))
    if result.failed or (result.kept and not check):
        raise ResultCode(ExitCode.CONFIG)
    if check and result.acted:
        raise ResultCode(ExitCode.DRIFT)


def _report_recovery(result: Recovery, lock: str) -> None:
    done = not result.checked
    if result.lock is not None:
        typer.echo(f"unlocked\t{lock}")
        verb = "removed" if done else "would remove"
        typer.echo(f"{verb} the stale lock: {result.lock}", err=True)
    for settlement in result.settlements:
        for step in settlement.steps:
            typer.echo(f"{step.action}\t{step.path}")
        failed = settlement.failed or settlement.damaged
        if failed is not None:
            typer.echo(
                f"error: transaction {settlement.tx} "
                f"{'could not' if done else 'cannot'} be settled: "
                f"{failed}; its journal stays incomplete",
                err=True,
            )
            continue
        typer.echo(settlement.summary(done=done), err=True)
        for step in settlement.kept:
            if step.beside is not None:
                where = f"its earlier content {'is' if done else 'would go'} in {step.beside}"
            else:
                where = "the transaction had created it"
            typer.echo(
                f"kept: {step.path} changed since transaction {settlement.tx} wrote it; "
                + where,
                err=True,
            )
    if not result.acted:
        typer.echo("nothing to recover", err=True)


@app.command(epilog=EPILOG)
def providers(ctx: typer.Context) -> None:
    """List the loaded providers in load order: name, origin, type, fingerprint, kinds.

    stdout carries one line per provider, `name<TAB>origin<TAB>type<TAB>fingerprint<TAB>kinds`;
    model overrides as `model:<kind>`, the root model as `data_model`.

    Exit codes: 0 success, 1 configuration error, 2 invalid input, 6 internal error.
    """
    project = _load(ctx, require_data=False)
    fingerprints = project.registry.fingerprints()
    for provider in project.registry.providers:
        kinds = ", ".join(sorted(provider.manifest.kinds)) or "-"
        kind_of = "code" if provider.code else "declarative"
        typer.echo(
            f"{provider.name}\t{provider.origin}\t{kind_of}\t{fingerprints[provider.name]}\t{kinds}"
        )
    for kind, override in sorted(project.model_overrides.items()):
        typer.echo(
            f"model:{kind}\t{', '.join(override.origins)}\tcode\t{override.fingerprint}\t"
            f"{', '.join(override.references)}"
        )
    if project.root_model is not None:
        info = project.root_model
        typer.echo(
            f"data_model\t{info.origin}\tcode\t{info.fingerprint}\t{info.reference}"
        )


@app.command(epilog=EPILOG)
def explain(
    ctx: typer.Context,
    record_id: Annotated[str, typer.Argument(metavar="ID", help="Record ID.")],
) -> None:
    """Name the digest parts of a record's documents that moved since the lock.

    Parts: data, refs, files, templates, meta, config, api, providers.

    stdout carries, per document, a line `path (kind, part)` followed by indented lines, one
    per source or moved part.

    Exit codes: 0 success, 1 configuration error or unknown ID, 2 invalid input,
    6 internal error.
    """
    project = _load(ctx)
    for line in explain_record(project, project.resolve_id(record_id)):
        typer.echo(line)


@app.command(epilog=EPILOG)
def doctor(ctx: typer.Context) -> None:
    """Check the project: declared providers, sections, wrap width, outputs, degradations.

    The report goes to stdout: one line per finding, `note: ...` or `problem: ...`.

    Exit codes: 0 no problems (notes may be printed), 1 configuration problems, 2 record data
    problems (such as one-sided links) and no configuration problems, 6 internal error.
    """
    report = diagnose(_data(ctx))
    for note in report.notes:
        typer.echo(f"note: {note}")
    for problem in [*report.problems, *report.input_problems]:
        typer.echo(f"problem: {problem}")
    if report.problems:
        raise ResultCode(ExitCode.CONFIG)
    if report.input_problems:
        raise ResultCode(ExitCode.INPUT)


def _linter(project: Project) -> Linter:
    """The configured linter (config/chancellor/linter), built from its arguments."""
    ref = project.config.linter
    linter_type = project.type_class("linters", ref.type)
    try:
        return linter_type(**ref.arguments())
    except ValidationError as exc:
        raise ConfigError(f"Invalid arguments for linter {ref.type}: {exc}") from exc


USAGE_EXIT = 2
"""Exit code the command-line parser uses for misuse; chancellor reports it as 1."""


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return its exit code; misuse maps to 1, surprises to 6.

    Commands raise `ChancellorError` for expected failures and `ResultCode` for findings, never
    `SystemExit` with a code, so the parser's `USAGE_EXIT` on misuse is unambiguous.
    """
    command = typer.main.get_command(app)
    try:
        command.main(args=argv, prog_name="chancellor", standalone_mode=True)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
        return int(ExitCode.CONFIG) if code == USAGE_EXIT else code
    except ChancellorError as exc:
        if str(exc):
            typer.echo(f"error: {exc}", err=True)
        return int(exc.code)
    except Exception:  # pylint: disable=broad-exception-caught
        typer.echo("internal error:\n" + traceback.format_exc(), err=True)
        return int(ExitCode.INTERNAL)
    return int(ExitCode.SUCCESS)


def run() -> None:
    """Console-script entry point."""
    sys.exit(main())
