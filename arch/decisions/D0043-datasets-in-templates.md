---
title: Load Additional Data Files Into the Template Context as Datasets
id: D0043
uuid: 30a8a336-a592-49e0-a9b6-98e2a89c87f4
addresses:
  - R0026
short_title: Datasets in Templates
description: >-
  Configured data files, each with an optional model, are visible to templates as `datasets.<name>`;
  a document rebuilds only when a dataset it reaches changes.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:36062597483cd9682d5dc01b8b4e48bf648dc1cf373fd95f3808980b4e963b05
---

## Context

Templates see a record's own data, its references and the record-set metadata. Some documents need
data that is not a record, such as the list of a project's branches; a record kind per such list was
rejected by the maintainer.

## Decision

- `config/protonotary/datasets.<name>` declares a dataset as `{file, model}`: `file` is a path
  relative to the project root and confined to it, `model` an optional import path written like
  `kinds.<kind>.model`.
- Templates read a dataset as `datasets.<name>`, and `datasets` is a reserved name of the template
  context. With a model the data is validated and templates see its JSON form; without one they see
  the YAML as JSON-compatible values.
- A missing dataset file is reported at INFO level, like a missing kind data file (D0019); a
  template that reads the dataset then fails unless it uses `default` or `optional` (D0045).
- A digest part `datasets` holds, per document, the digests of the datasets the document reaches,
  found statically in its templates and templated data fields; a use that cannot be resolved
  statically reaches every dataset.
- `datasets.<name>.file` is a layout key: moving or reformatting a dataset file rebuilds nothing.
- A change of the code or schema of a dataset's model rebuilds only the documents that reach the
  dataset; adding, removing or re-pointing a dataset changes `config`, so it rebuilds every
  document; this amends D0018.
- The lock records the `datasets` part per document and every dataset's digest, so `explain` names a
  changed dataset.

## Alternatives Considered

- A top-level `datasets` facet in any data file: rejected, because the top level holds only module
  keys and kind sections (D0012, S0002) and the merge rules would need an exception.
- A record kind per dataset: rejected by the maintainer.
- Context names `data` or `context`: not chosen.

## Consequences

- Editing a dataset rebuilds only the documents that read it, and `explain` says so.
- The lock gains a digest part, so its format version rises past `0.3.0` (D0059).

## References and Links

- **Related decisions**:
  - [D0018: Whole-Set Provider Part](D0018-whole-set-provider-part.md)
  - [D0019: Per-Kind Data Files](D0019-per-kind-data-files.md)
  - [D0044: Templated Data Fields](D0044-templated-data-fields.md)
  - [D0045: Template Helpers](D0045-template-helpers.md)
  - [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md)

## Notes

Implementation is planned for 0.1.0a3, moved from 0.1.0a2 by the maintainer on 2026-12-02; S0002,
S0004 and S0006 are amended with it.
