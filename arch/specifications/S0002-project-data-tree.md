---
title: Project Data Tree Layout and Merge Rules
id: S0002
uuid: 0df025b0-29d2-4a82-a4bb-dc3c8ed8045d
addresses:
  - R0003
  - R0010
  - R0011
  - R0012
  - R0013
  - R0014
  - R0015
  - R0018
short_title: Project Data Tree
description: >-
  Top-level layout of the project data tree, protonotary's configuration keys, and how several data
  files merge.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:e24ed7826ea7af3e94503002c771bb593a15627561a6d611d642b636886d6eba
---

## Context

One YAML file, or several, is the source of truth for records and for the configuration of the tools
that read them.

## Subject

- The data file `protonotary.yaml`, the files it includes, and their merged tree.
- The keys under `_api/protonotary` and `config/protonotary`.
- Excluded: the fields of individual record kinds, which their models define.

## Terms

- Data file: the main file, found as `--data`, else `$PROTONOTARY_DATA`, else the nearest
  `protonotary.yaml` upwards from the working directory. Planned for 0.1.0a2: with a root named
  directly, the upward search starts at the working directory when it lies inside the root, else at
  the root, and never goes above the root (D0062).
- Module: a tool owning one key under `_api` and one under `config`, such as `protonotary`.
- Kind section: a top-level key holding the core document and records of one kind.

## Specification

### Top level

```yaml
_api:
  protonotary:
    version: "2.0.0"
    kind: project_records
config:
  protonotary:
    kinds:
      decisions:
        data: arch/data/decisions.yaml
decisions:
  core: {}
  records: []
```

- Protonotary reads its own keys `_api.protonotary`, `config.protonotary` and `meta.protonotary`
  (S0008) and the kind sections; any other top-level section belongs to another module (R0010) and
  is ignored.
- `_api.protonotary` has `version: "2.0.0"` and `kind: project_records`. Planned for 0.1.0a2:
  `0.3.0`; a data file still declaring `2.0.0` is refused (D0059).
- A kind section holds `core`, the core document, and `records`, the list of records.
- Keys under another module of `_api` or `config` are preserved and never read by protonotary.
- A tree without the scoped layout is refused with a message showing the new shape.
- Every top-level section encountered is logged at INFO level (D0027).

### Protonotary configuration

- `providers`: list of local providers, each `{name, path}`; only in the main data file.
- `include`: data-tree files or folders to merge, relative to the project root; a folder contributes
  its `*.yaml` files in name order; only in the main data file. The write pipeline's state tree is
  never included (S0012).
- `loaders`: the configuration loaders, default `["builtin.data_file"]`, by type address or import
  path (D0034).
- `wrap_width`: positive integer, default 100.
- `formatter` and `linter`: a type address under `type` plus the type's arguments; `linter` is a
  report-only key and stays out of the configuration digest (D0020).
- `serve`: the MCP server's settings `max_tier`, `allow_exec` and `mode` (S0013); they stay out of
  the configuration digest (D0020).
- `kinds.<kind>.folder` and `kinds.<kind>.templates`: per-kind output folder and template addresses,
  defaulting to the provider's. A kind has exactly one folder; a list of folders is a later
  extension, never globs.
- `kinds.<kind>.data`: the file holding the kind's section, relative to the project root; a missing
  file means no data yet, reported at INFO and never a degradation, and the kind's documents are
  kept (D0019).
- `kinds.<kind>.model` and `kinds.<kind>.core_model`: a subclass of the provider's record or core
  model, as `path/to/file.py:Class` or `module:Class` (D0025).
- `data_model`: a supplied root model as `module:Class`, built from protonotary's public bases;
  output folders stay configurable alongside it (D0030).
- `snapshot`: optional path for a JSON export of the validated data; a layout key (D0020, D0028).
- `lock`: lock file path, default `protonotary.lock`; a layout key (D0020).
- `lock` and `snapshot` must not equal any file protonotary reads while loading (the main data file
  and its includes, every kind's `data` file, also a missing one, the files configuration loaders
  read, local provider manifests, templates, Python sources named by settings such as
  `path/to/file.py:Class`, and the root markers `pyproject.toml`, `protonotary.yaml` and a `.git`
  file present in the project root), a document path, planned or recorded in the lock, or each
  other, compared resolved and case-folded; such a path exits 1 while planning, before anything is
  written, also under `--check` and when it comes from `--set` (D0052).
- `state`: the write pipeline's state tree, default `.protonotary/` at the project root; a layout
  key (D0020, S0012).
- The bootstrap keys `providers`, `include`, `loaders` and `data_model` are read only from the main
  data file, and `--set` cannot reach them (D0042).
- Planned for 0.1.0a2: `root_discovery`: `data-file` (default) or `repository`, how the project root
  is found; a bootstrap key read only from the main data file, which `--set` cannot reach; with
  `--root` and `$PROTONOTARY_ROOT` it stays out of the configuration digest (D0020, D0062).
- An unknown key is an error naming the loaded providers and the nearest valid keys.
- Configuration loads in two phases: phase one reads `_api/protonotary` and the provider list
  against a fixed bootstrap schema; phase two validates all of `config/protonotary` against the
  model merged from the provider set, the only configuration schema (D0004).
- A setting can be overridden for one run with `--set KEY=VALUE` (D0034).

### Merging files

- Mappings merge key-wise.
- Record lists of a kind section concatenate.
- A value defined in two files is an error naming both files.
- A record ID appearing twice is an error naming both records and files.
- The file layout enters no digest; provenance per section and record is recorded in the lock.

### Writing data

Data write-back goes through the write pipeline (S0012); implemented for 0.1.0a2.

- Protonotary writes no key another module owns; it writes a kind section only through the kind
  model's `model_save` (R0010).
- A changed record is written back to the file it came from.
- A new record goes to the kind's `kinds.<kind>.data` file when one is set, else to the main data
  file.
- Writing keeps comments, key order and quoting where the YAML round trip can.
- A data file keeps its newline style on write-back: a file with CRLF line endings is written with
  CRLF (maintainer, 2026-12-02).
- Planned for 0.1.0a2: `propose` and a `build` without `--check` or `--strict` write the `uuid` of
  every item that lacks one into the data (D0058).

### Paths

- The project root is the nearest folder above the data file holding `pyproject.toml` or `.git`,
  else the data file's folder. Planned for 0.1.0a2: this rule becomes the preference `repository`,
  and by default protonotary's own data file is preferred (D0061).
- Planned for 0.1.0a2: the project root is found by a hierarchy (D0061). A location named directly
  on the command line or in the environment wins; otherwise a preference set on the command line, in
  the environment or in protonotary's configuration decides, and by default it prefers protonotary's
  own data file over `pyproject.toml` and `.git`. Details in D0062.
- Planned for 0.1.0a2: `--root <folder>`, else `$PROTONOTARY_ROOT`, names the root directly and wins
  over every preference; a relative path resolves against the working directory (D0062).
- Planned for 0.1.0a2: otherwise the setting `root_discovery` decides, taken from
  `--root-discovery`, else `$PROTONOTARY_ROOT_DISCOVERY`, else `config/protonotary/root_discovery`
  in the main data file, else the default `data-file` (D0062).
- Planned for 0.1.0a2: `data-file` makes the folder holding the data file the root, whatever the
  file's name; `repository` is the rule above, the nearest folder holding `pyproject.toml` or
  `.git`, with the subfolder rule below (D0062).
- Planned for 0.1.0a2: under `data-file`, a `protonotary.yaml` in a subfolder of a repository makes
  the subfolder the root and its configured paths relative to it (D0062).
- Planned for 0.1.0a2: a named root that is not an existing folder, an unknown `root_discovery`
  value, a data file outside a named root and `--set root_discovery=...` exit 1 (D0062, S0005).
- Protonotary's own location and its own `pyproject.toml` never take part in finding the root.
- A `protonotary.yaml` in a subfolder of a repository takes the repository's root as the project
  root unless the subfolder itself holds a `pyproject.toml` or `.git`; its configured paths are then
  relative to the repository root, not to the subfolder. Planned for 0.1.0a2: this holds only under
  `root_discovery: repository` (D0061, D0062).
- Every configured path is relative to the project root and must resolve inside it, symlinks
  included.
- Paths are stored repo-relative in POSIX form.
- Every path from data, configuration, the lock or a code reference is resolved with symlinks and
  must lie inside the project root; an escape exits 1 (D0051).
- A document path is refused with exit 1 while planning when a file name is not a single name, is
  one Windows refuses (reserved device names, `<>:"|?*\`, control characters, a trailing space or
  dot) or is longer than 255 UTF-8 bytes, or when the path is longer than 240 characters relative to
  the root; on every platform (D0053).

## Conformance

- Top level and configuration: `protonotary schema config` prints the merged configuration schema;
  the scoped-layout tests in `tests/test_project.py`.
- Merging: a split-file test shows equal digests for one file and several.
- This repository: `protonotary build --check` over `protonotary.yaml`, which names each kind's file
  with `kinds.<kind>.data`.

## References and Links

- **Governing decision**:
  - [D0012: Facet-Scoped Data Tree](../decisions/D0012-facet-scoped-data-tree.md)
  - [D0019: Per-Kind Data Files](../decisions/D0019-per-kind-data-files.md)
  - [D0025: Model Override in Configuration](../decisions/D0025-model-override-in-configuration.md)
  - [D0027: Log Top-Level Sections](../decisions/D0027-log-top-level-sections.md)
  - [D0030: Root Models by Inheritance](../decisions/D0030-root-models-by-inheritance.md)
  - [D0042: Configuration Merge Rules](../decisions/D0042-configuration-merge-rules.md)
  - [D0051: Paths Stay in Scope](../decisions/D0051-paths-stay-in-scope.md)
  - [D0052: No Overlapping Lock or Snapshot](../decisions/D0052-no-overlapping-lock-or-snapshot.md)
  - [D0053: Portable Documents](../decisions/D0053-portable-documents.md)
  - [D0061: Root Discovery Hierarchy](../decisions/D0061-root-discovery-hierarchy.md)
  - [D0062: Root Discovery Details](../decisions/D0062-root-discovery-details.md)
- **Format version and record identity**:
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
  - [D0059: API Versions in Major Zero](../decisions/D0059-api-versions-in-major-zero.md)

## Notes

None.
