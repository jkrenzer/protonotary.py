---
title: Decision Documentation Core Document
id: D0000
uuid: 1e628162-e2b2-4264-a38a-671b3f12aebf
short_title: Decision Core
description: Rules for protonotary's decision records and the index of all decisions.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:7b93555863830633f9c5225144daa11f5eb604e143a0d9e28e023e5378b67696
---

## Introduction

This document is the core and root of protonotary's decision documentation. A decision record,
identified as `D####`, states one choice taken for protonotary, the alternatives that were evaluated
and the consequences. The need behind a decision belongs in a requirement record, the resulting
format or interface in a specification record.

The records are data in `arch/data/decisions.yaml` and are rendered by protonotary itself.

## Rules

Following rules are to be applied to the files in this folder:

- Do not edit the rendered documents. Change the data in `arch/data/` and run `protonotary build`.
- One record covers one decision actually taken, not one question or one table row.
- File names are lower-kebab-case of the record ID and short title.
- Short and long title shall be descriptive and specific.
- Use clear language and be concise but do not resort too much to short or partial sentences.

Following rules are to be applied to the content of a record:

- List the requirements the decision addresses in `addresses`, and keep their `addressed_by`
  consistent.
- Keep the rationale in the record, not in a commit message.
- A decision taken during implementation and not yet confirmed by the maintainer has the state
  `proposed`.

## Decisions

- [D0001: Model Owns Record Logic](D0001-model-owns-record-logic.md): Record models validate,
  default and serialize; templates render the body only and never repair or re-check data.
- [D0002: Providers With Prefix Addressing](D0002-providers-with-prefix-addressing.md): One
  mechanism, the provider, carries every contribution, and each contribution is addressed as
  `<provider>/<name>` so nothing shadows anything silently.
- [D0003: Coarse Environment Digest](D0003-coarse-environment-digest.md): One fingerprint covers the
  resolved provider set and one digest the whole of `config/protonotary`; any change in either
  rebuilds every document protonotary owns.
- [D0004: Config Loader Interface](D0004-config-loader-interface.md): Configuration comes from a
  loader interface whose sources follow pydantic-settings; the first release has one loader reading
  the data file.
- [D0005: Pydantic Models and Schema Fingerprints](D0005-pydantic-models-and-schema-fingerprints.md):
  A kind's model is an imported Pydantic v2 class by default, schema-first input sits behind a
  `[schema]` extra, and a model is fingerprinted by the JSON Schema it emits.
- [D0006: JCS Canonical Form](D0006-jcs-canonical-form.md): Canonical bytes are JCS (RFC 8785) over
  the validated dump with defaults filled, and digests are written `c1:sha256:<hex>`.
- [D0007: Generation Tooling in the schema Extra](D0007-generation-tooling-in-the-schema-extra.md):
  Model generation is protonotary's own plugin module inside the `[schema]` extra, with its settings
  documented flag by flag and pre-commit hooks for it and the check commands.
- [D0008: Formatter and Linter by Type](D0008-formatter-and-linter-by-type.md): Formatter and linter
  are configured as types resolved through the registry; mdformat is the default formatter and the
  default linter is none, which makes `lint` fail.
- [D0009: Abstract Classes and Six Model Hooks](D0009-abstract-classes-and-six-model-hooks.md):
  Every extension point is an abstract base class in `protonotary.api`, implemented by the built-ins
  too, and the model interface has six hooks for loading, validation, canonicalization, indexing,
  serialization and saving.
- [D0010: Fixed Exit Codes](D0010-fixed-exit-codes.md): Protonotary returns one of eight exit codes
  with fixed meanings from every command.
- [D0011: Runtime Dependencies](D0011-runtime-dependencies.md): mdformat and `rfc8785` are required,
  pymarkdownlnt and application-properties are dropped, and YAML is read and written with
  ruamel.yaml only.
- [D0012: Facet-Scoped Data Tree](D0012-facet-scoped-data-tree.md): The data tree is scoped by facet
  with protonotary's keys under `_api/protonotary`, `config/protonotary` and `meta/protonotary`, its
  kind is `project_records`, and the old layout gets no shim.
- [D0013: Built-In Flavours](D0013-built-in-flavours.md): The first release ships the
  `builtin.jkrenzer` flavour only; Nygard joins the built-ins later and ECSS comes as a plugin
  module.
- [D0014: Defer Prose Documents](D0014-defer-prose-documents.md): The first release builds records
  only and keeps rendering open for template-to-template rendering and document-walking functions.
- [D0015: Versions Freeze at Releases](D0015-versions-freeze-at-releases.md): Protonotary's version
  and the document versions stay the same across commits and are frozen only by a release that
  increments the SemVer normal version or pre-release version; a change in build metadata alone
  never requires a new document version.
- [D0016: No Markdown Import](D0016-no-markdown-import.md): Protonotary ships no command that parses
  records back from Markdown; a project that needs one subclasses the model's load hook.
- [D0017: Editable Install Detected](D0017-editable-install-detected.md): An editable install of
  protonotary is no degradation when its code changes are caught by the source digest; `--strict`
  means fully reproducible.
- [D0018: Whole-Set Provider Part](D0018-whole-set-provider-part.md): The providers part is one
  digest per build over the provider set and every fingerprint, so any provider change rebuilds
  every document.
- [D0019: Per-Kind Data Files](D0019-per-kind-data-files.md): `kinds.<kind>.data` names the file
  that holds a kind's records; `kinds.<kind>.folder` is where the kind's documents go.
- [D0020: Config Digest by Protonotary](D0020-config-digest-by-protonotary.md): Configuration
  loaders return data only; protonotary digests the validated configuration with defaults filled and
  without layout keys.
- [D0021: Fingerprinted Code Does Not Degrade](D0021-fingerprinted-code-does-not-degrade.md): Code
  and resources protonotary can hash completely are no degradation; an unversioned provider hashed
  completely raises only an INFO message.
- [D0022: Own Golden Fixtures](D0022-own-golden-fixtures.md): Synthetic sample records and their
  committed renders guard protonotary's output between versions.
- [D0023: One Write Path](D0023-one-write-path.md): Nothing is written outside the state tree except
  by `apply`, and `output_path_for` is the only place output paths are built.
- [D0024: Model Hook Names](D0024-model-hook-names.md): The six model hooks are named `model_load`,
  `model_validate`, `model_canonicalize`, `model_index`, `model_serialize` and `model_save`.
- [D0025: Model Override in Configuration](D0025-model-override-in-configuration.md): A project
  replaces a kind's record or core model with a subclass of the provider's model, named in
  `config/protonotary` as `kinds.<kind>.model` or `kinds.<kind>.core_model`.
- [D0026: CLI Changes While Coding](D0026-cli-changes-while-coding.md): `hash [IDS]` and
  `schema data` replace the old forms `hash INPUT` and `schema architecture`, without aliases.
- [D0027: Log Top-Level Sections](D0027-log-top-level-sections.md): Protonotary logs every top-level
  section of the data tree it encounters at INFO level, and the user documentation explains raising
  the log level to investigate the YAML.
- [D0028: Data Snapshot Export](D0028-data-snapshot-export.md): On request, protonotary writes the
  validated data tree as JSON to a configured path; the snapshot is output, never input.
- [D0029: Usage Errors and Ref Resolution](D0029-usage-errors-and-ref-resolution.md): Command-line
  misuse exits 1, and a reference shaped like a registered kind's ID must resolve; external
  references are written so they cannot be mistaken for one.
- [D0030: Root Models by Inheritance](D0030-root-models-by-inheritance.md): A supplied root model
  inherits from base classes protonotary provides, which bring every field and its default,
  configuration included; it does not block output folders.
- [D0031: One Code Fingerprint Path](D0031-one-code-fingerprint-path.md): Every piece of Python code
  protonotary loads is fingerprinted by one function, by its distribution version, its source digest
  or its static import closure.
- [D0032: Reference Dependencies](D0032-reference-dependencies.md): A reference declares with
  `depends` whether its document reads the target's ID, its file name or its data, and only that can
  rebuild the document or reach its template.
- [D0033: One-Hop References](D0033-one-hop-references.md): A template sees a referenced record's
  declared context but not that record's own references; reaching further is an error.
- [D0034: Config Loaders and Overrides](D0034-config-loaders-and-overrides.md):
  `config/protonotary/loaders` names the loaders by type, and `--set KEY=VALUE` overrides a setting
  for one run, recorded in the lock.
- [D0035: Unvouched Documents Kept](D0035-unvouched-documents-kept.md): Documents an unusable lock
  still names are reported as orphans and kept, and unknown files in a kind's output folder are
  warned about and kept; `doctor` flags them.
- [D0036: Versioning Mechanism](D0036-versioning-mechanism.md): Protonotary keeps the record-set
  version in a `meta` facet, validates versions through a pluggable version scheme that defaults to
  no checks, and resolves bare and absolute references.
- [D0037: SemVer for Records](D0037-semver-for-records.md): This project versions every record
  revision and the record set with SemVer 2.0.0, writes absolute IDs as `<version>:<id>`, and starts
  the record set at `0.1.0`.
- [D0038: Version Increment Policy](D0038-version-increment-policy.md): A version increments by the
  highest impact of the changes since the last version: MAJOR when an absolute ID would mislead,
  MINOR when content is added or firmed up, PATCH for corrections.
- [D0039: Commands and Options Specified](D0039-commands-and-options-specified.md): Protonotary's
  commands and options are covered by a specification; `build` writes by default, and every writing
  command has an option that shows what would happen without writing.
- [D0040: One Check Option Name](D0040-one-check-option-name.md): `--check` is the general preferred
  name of the option that shows what a writing command would do without writing, for current and
  future commands; there is no `--dry-run` and no `--write`.
- [D0041: SemVer Files, PEP 440 Package](D0041-semver-files-pep-440-package.md): Every version
  written in protonotary's files and records follows SemVer 2.0.0; the Python package follows PEP
  440, with a one-to-one mapping of pre-release spellings.
- [D0042: Configuration Merge Rules](D0042-configuration-merge-rules.md): `kinds` merges field by
  field and other nested values replace each other whole; root-model and bootstrap rules settle
  which source and model apply.
- [D0043: Datasets in Templates](D0043-datasets-in-templates.md): Configured data files, each with
  an optional model, are visible to templates as `datasets.<name>`; a document rebuilds only when a
  dataset it reaches changes.
- [D0044: Templated Data Fields](D0044-templated-data-fields.md): A model marks the fields whose
  strings are Jinja2 templates; protonotary renders them once, sandboxed, before the document
  template.
- [D0045: Template Helpers](D0045-template-helpers.md): Templates tolerate chained access to
  undefined values and get the helpers `default`, `optional`, `defined` with a field argument and
  `modeled`, usable on any field.
- [D0046: Journalled Write Transactions](D0046-journalled-write-transactions.md): Every `apply` is a
  journalled, all-or-nothing transaction with atomic file writes and backups; `recover` rolls an
  interrupted one back, and a blocked write exits 7.
- [D0047: Operation Effect Classes](D0047-operation-effect-classes.md): Each operation declares an
  effect class, `read`, `stage`, `write` or `destructive`, and whether it executes external
  processes; options and MCP exposure follow from it.
- [D0048: Stdout for Results Only](D0048-stdout-for-results-only.md): stdout carries only a
  command's documented results; progress, state, warnings and errors go to stderr, and a structured
  mode delivers both together.
- [D0049: Build Output Streams](D0049-build-output-streams.md): `build` prints each document's
  status and the lock line to stdout and its degradations to stderr.
- [D0050: Files Qualifying for lint --files](D0050-files-qualifying-for-lint-files.md):
  `lint --files` accepts a path if it is the document of a record or of a lock entry, ignores lock
  entries outside the project root, and exits 1 for any other or missing path.
- [D0051: Paths Stay in Scope](D0051-paths-stay-in-scope.md): Every path protonotary takes from
  data, configuration, the lock, a journal, command-line arguments or a provider manifest is
  resolved and must lie inside its allowed root; a symlink that resolves outside is refused, and an
  escape exits 1.
- [D0052: No Overlapping Lock or Snapshot](D0052-no-overlapping-lock-or-snapshot.md): A lock or
  snapshot path that equals a file protonotary reads while loading, a document path or the other of
  the two is refused with exit 1 before anything is written.
- [D0053: Portable Documents](D0053-portable-documents.md): Document paths that some platform cannot
  hold are refused while planning, and a document that differs only in CRLF or LF line endings
  counts as unchanged.
- [D0054: Authority Tiers](D0054-authority-tiers.md): The MCP server offers its tools by four
  authority tiers over the effect classes of D0047, `propose` by default; running a configured
  linter needs the separate switch `--allow-exec`, and a project file can only lower either.
- [D0055: One Result Structure](D0055-one-result-structure.md): Every operation is one function that
  returns a result model; the command line, the JSON mode, the MCP server and the pydantic-ai
  toolset only print, serialise or return that result and translate its errors.
- [D0056: Tool Disclosure Modes](D0056-tool-disclosure-modes.md): `serve --mode tools|search|code`
  lists every tool of the tier, offers fastmcp's tool search, or offers fastmcp's experimental code
  mode; the default is `tools`.
- [D0057: Stable Record UUIDs](D0057-stable-record-uuids.md): Every leaf model has a `uuid` field
  for stable identity; a new item without one gets a UUID4, and the lock records it so that a change
  is an error.
- [D0058: Record UUID Details](D0058-record-uuid-details.md): Every record and core document carries
  a mandatory lowercase `uuid`; `propose` and a plain `build` fill in missing ones, the lock pairs
  each ID with its `uuid`, and a changed `uuid` is an error; a reference may name a record by its
  `uuid`.
- [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md): Every `_api` version
  moves to major 0: data tree and lock to `0.2.0`, provider manifest to `0.1.0`; record identity is
  the step to `0.3.0`, and files declaring a former version are refused.
- [D0060: UUID and Version Refusals](D0060-uuid-and-version-refusals.md): `build --check`,
  `build --strict` and `check_project` exit 2 on an item without `uuid`, naming `propose` and
  `build`; a data file or provider manifest with a former `_api` version exits 1, a former lock is
  ignored.
- [D0061: Root Discovery Hierarchy](D0061-root-discovery-hierarchy.md): The project root is found by
  a hierarchy: a location named directly wins; otherwise a preference decides, which by default is
  protonotary's own data file and can be changed in its configuration, the environment or on the
  command line.
- [D0062: Root Discovery Details](D0062-root-discovery-details.md): `--root` and `$PROTONOTARY_ROOT`
  name the root; the preference `root_discovery` (`data-file` by default, or `repository`) is set by
  `--root-discovery`, `$PROTONOTARY_ROOT_DISCOVERY` or the configuration, in that order.
