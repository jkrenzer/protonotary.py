---
title: Render Model-Marked Data Fields as Jinja2 Templates
id: D0044
uuid: 5060b354-77c3-44ff-b1de-6bb7e407a984
addresses:
  - R0022
short_title: Templated Data Fields
description: >-
  A model marks the fields whose strings are Jinja2 templates; protonotary renders them once,
  sandboxed, before the document template.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:e1d0dbecf87c0c7112fd1e1f6e3d2fc34598b28bbdd2dfbe1ebcfeba55422a99
---

## Context

Some record text is best generated, such as a table of branches drawn from a dataset (D0043). The
maintainer asked for Jinja2 template syntax in data fields, so that a statement can hold a loop that
generates a list or a table.

## Decision

- A model marks each field whose strings are Jinja2 templates with the `Templated` marker, written
  into the JSON Schema as `x-protonotary-templated`; unmarked strings stay literal.
- Front-matter fields may be marked as well.
- Marked strings are rendered before the document template, and once: their output is not rendered
  again, and they see the raw values of sibling fields.
- They render in a sandboxed environment with the same helpers as document templates (D0045), and
  see the record's raw data as `record`, `refs`, `meta`, `absolute_id` and `datasets`.
- A data template may include provider templates and import their macros; `extends` is not allowed,
  because a data string is a fragment, not a document; the templates it reaches join the document's
  `templates` digest part.
- The raw template text is the record's data and enters its `data_hash`; what a data template reads
  is digested in the parts that cover it already.
- A failing data template is an input error naming the record, the field path and the line.

## Alternatives Considered

- A filter per field in the provider's template: not chosen, because a data author could not see
  where Jinja2 works.
- Jinja2 in every string: rejected, because a literal `{{`, such as `${{ }}`, would silently change
  meaning.
- Data templates without include or import: not chosen by the maintainer.
- `extends` in data templates: rejected by the maintainer.

## Consequences

- Marking a field changes the model's schema digest, so every document rebuilds once (D0018).
- The first use is the branch specification, whose branch list is generated from a dataset.

## References and Links

- **Related decisions**:
  - [D0043: Datasets in Templates](D0043-datasets-in-templates.md)
  - [D0045: Template Helpers](D0045-template-helpers.md)

## Notes

Implementation is planned for 0.1.0a3, moved from 0.1.0a2 by the maintainer on 2026-12-02.
