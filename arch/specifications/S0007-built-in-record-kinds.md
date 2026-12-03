---
title: Built-In Record Kinds of builtin.jkrenzer
id: S0007
uuid: 1db49e78-79aa-4388-b698-3c4626f6b3e4
addresses:
  - R0001
  - R0027
short_title: Built-In Record Kinds
description: >-
  Fields, validation rules, core documents and rendering of the decision, requirement and
  specification kinds that ship as `builtin.jkrenzer`.
tags: []
author: jkrenzer
date: '2026-10-30'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:158a24fb43cd4b826692428a559f7adb7c8c4dc452ab3ea91022570b1b19f1be
---

## Context

The built-in provider is what a project gets from an empty configuration. Its models are the single
source of truth for the accepted inputs; this record states them in one place.

## Subject

- The decision, requirement and specification kinds of `builtin.jkrenzer`, their core documents and
  their rendered documents.
- Excluded: the data-tree layout (S0002) and the digests (S0003, S0006).

## Terms

- Record: one entry of a kind section's `records`.
- Core document: the one `core` entry of a kind section.
- Not given: an optional value that is omitted, null or blank.

## Specification

### Kinds and files

- The kinds are `decisions`, `requirements` and `specifications`, with the aliases `adr`, `arr` and
  `asr` for their records and `adr-core`, `arr-core` and `asr-core` for their core documents.
- The kinds ship as the built-in provider `builtin.jkrenzer`, loaded from package resources.
- The default output folders are `arch/decisions`, `arch/requirements` and `arch/specification`.
- Record IDs match `D####`, `R####` and `S####`; the core documents are `D0000`, `R0000` and
  `S0000`.
- A document's file name is `<id>-<short title in lower kebab case>.md`.

### Common fields

- Every record and core document has `title`, `id`, `description`, `author`, `state` and
  `revisions`; `short_title`, `tags` and `date` are optional.
- `short_title` defaults to `title` and `date` to the first revision's date; `version` is computed
  from the last revision.
- A tag is a nonempty string or a nonempty mapping of strings to strings.
- An optional value that is not given validates as absent, a null list as an empty list.
- A revision has `version`, `date` and `description`; revisions are at least one, oldest first and
  unique by version, and versions follow the configured versioning scheme (S0008).
- Text must contain non-whitespace characters; an unknown field name fails; every violation is
  reported, and the command exits 2.
- Every model field carries a description written for human authors and AI agents.

### Record identity

Decided by the maintainer on 2026-12-03 (D0057, D0058).

- Every record and core document has a mandatory `uuid` that establishes its stable identity (D0057,
  D0058).
- The models declare `uuid` optional: a record without it validates, `render` and `lint` accept such
  an input and render it without `uuid`, and the JSON Schema does not list it as required. The
  project requires it: `build --check`, `build --strict` and `doctor` exit 2 on an item of the data
  without it (D0058, D0060).
- `uuid` is the canonical lowercase hyphenated form of 36 characters; any UUID version is accepted,
  protonotary generates version 4, and another spelling fails with exit 2.
- `propose`, in every form, and a `build` without `--check` or `--strict` fill in a UUID4 for every
  item without `uuid` (D0058, S0012).
- A record that `propose <kind> <INPUT>` replaces keeps its `uuid` when the input gives none
  (D0058).
- The reference fields accept a record's `uuid` besides its ID (S0004).
- The rendered document's front matter carries `uuid` right after `id`, before a kind's link field
  (D0058).
- The documentation says that `uuid` is stable, never to edit it, and to drop it when copying a
  record.

### Record fields

- Every record has `context`; `references` and `notes` are optional. A reference has a
  `designation`, an optional `description` and optional `pointers`.
- A decision has `addresses`, `decision`, `alternatives` and `consequences`.
- A requirement has `addressed_by`, `requirement`, `goals`, `stakeholders` and `responsibility`.
- A specification has `addresses`, `subject`, `terms`, `specification` and `conformance`; a clause
  has a `designation`, an optional `description` and its `statements`.
- `addresses` and `addressed_by` are references with `depends="id"` and inverses of each other;
  `doctor` reports a link listed in one direction only.

### Core documents

- A core document has `introduction` and `rule_sets`, each rule set a `scope` sentence and its
  `rules`.
- Its `records` index is generated from the kind's records, ordered by ID, with short title,
  description, tags and file name; it is refused as input.
- An empty index renders "None.".

### Rendering

- The front matter is YAML serialized from the model in the kind's key order, followed by
  `data_hash`; a string longer than the wrap width is written as a folded block scalar.
- The body comes from the kind's template and is formatted by the configured formatter at
  `wrap_width`.
- An optional section that is not given renders "None.".
- A list item spanning several lines is indented under its marker, so nested bullets stay nested,
  and an item's trailing line break does not loosen the list.
- A reference renders its designation in bold, followed by its description, by a colon before its
  pointers, or by a period.
- A specification clause renders as a level-three heading with its description before its
  statements.

## Conformance

- `tests/test_models.py` and `tests/test_rendering.py` cover validation and rendering; the golden
  files under `tests/golden/` cover every kind and template.
- This repository's `arch/` documents pass `pymarkdown` and `mdformat --check`.

## References and Links

- **Governing decision**:
  - [D0001: Model Owns Record Logic](../decisions/D0001-model-owns-record-logic.md)
  - [D0013: Built-In Flavours](../decisions/D0013-built-in-flavours.md)
  - [D0057: Stable Record UUIDs](../decisions/D0057-stable-record-uuids.md)
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)

## Notes

None.
