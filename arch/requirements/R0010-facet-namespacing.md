---
title: The Data Tree Is Split by Facet With One Owner per Module
id: R0010
uuid: a1f556f4-e52f-49b4-abff-c4f8a77527bd
addressed_by:
  - D0012
  - D0027
  - D0028
  - S0002
short_title: Facet Namespacing
description: >-
  Protonotary and other tools can share one data tree: each tool's part is kept apart, and what
  belongs to others survives protonotary.
tags:
  - area: data-tree
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:da1f642f330dac96d999d46761bbdb885746e0f85997daac28e6d5c7b0493b21
---

## Context

Several tools read the same project data, as `pyproject.toml` holds shared data beside
`[tool.<name>]`. Record kinds are the shared part.

## Requirement

- One data tree can hold protonotary's data, other tools' data and record data shared by several
  tools side by side, without one tool breaking another.
- Each tool's configuration, interface version and metadata are kept apart from every other tool's,
  and shared record data is kept apart from any one tool's settings.
- Protonotary never changes data another tool owns; what it does not own survives every write it
  makes.
- The name under which protonotary keeps its own data can be changed, so that protonotary can be
  embedded as a sub-module.

## Goals

- One YAML file can serve protonotary and other tools without either breaking the other.

## Stakeholders

- Other tools sharing the data tree.
- Consumers embedding protonotary as a sub-module.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
