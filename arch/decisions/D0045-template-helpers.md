---
title: Offer Template Helpers for Missing, Unset and Unmodelled Values
id: D0045
uuid: 8c5840ef-7256-4c7e-b7be-a29f5c125b21
addresses:
  - R0022
short_title: Template Helpers
description: >-
  Templates tolerate chained access to undefined values and get the helpers `default`, `optional`,
  `defined` with a field argument and `modeled`, usable on any field.
tags: []
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:e4c50f1f77a7aeedd4727c6245b0b9986125a0746b8e2c8d35cf43db50799eec
---

## Context

Datasets without a model and missing dataset files bring values that may be absent. Under Jinja2's
strict undefined, `a.b.c | default("d")` fails at `a.b` before the filter runs, and the built-in
`defined` test cannot tell a value the data gave from a default the model filled in.

## Decision

- Templates run with a strict undefined that tolerates chained access: attribute and item access on
  an undefined value yields it again, while printing, iterating, comparing and truth tests still
  fail and name the first missing attribute.
- `default` is Jinja2's built-in filter, unchanged: the value, or the fallback if it is undefined;
  an explicit null stays null.
- The new filter `optional` gives the value if it is defined and not null, else an empty value that
  renders as an empty string, iterates as empty and is false.
- The `defined` test takes an optional field argument: `obj is defined("field")` is true when the
  data gave the field, even as null, and false when the model filled in a default.
- The new test `modeled`: `obj is modeled("field")` is true when the object's model declares the
  field, present in the data or not, and false for unmodelled data.
- The helpers may be used on any field, modelled or not.
- Data write-back serializes with `exclude_unset`, so a field the data gave stays given after a
  write.
- The helpers are built in; there is no extension point for template filters yet (S0004).

## Alternatives Considered

- Prefixed names such as `ch_default`, or a namespace: not chosen, because they drop the names the
  maintainer chose.
- Defaulting for unmodelled data only: not chosen by the maintainer.
- Write-back with `exclude_defaults`: rejected, because an explicit value equal to the default would
  be lost and `defined` would turn false.

## Consequences

- A template can render optional data without a guard per level.
- A missing value still fails a template that neither guards nor defaults it.

## References and Links

- **Related decisions**:
  - [D0001: Model Owns Record Logic](D0001-model-owns-record-logic.md)
  - [D0043: Datasets in Templates](D0043-datasets-in-templates.md)
  - [D0044: Templated Data Fields](D0044-templated-data-fields.md)

## Notes

Implementation is planned for 0.1.0a3, moved from 0.1.0a2 by the maintainer on 2026-12-02.
