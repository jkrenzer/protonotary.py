---
title: The Data Tree Is Split by Facet With One Owner per Module
id: R0010
addressed_by:
  - D0012
  - D0027
  - D0028
  - S0002
short_title: Facet Namespacing
description: >-
  Chancellor and other tools can share one data tree: each tool's part is kept apart, and what
  belongs to others survives chancellor.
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
data_hash: c1:sha256:bf6c82cac5c0ae85e483354bade0073222386c0d3530a197ea70285167d525f2
---

## Context

Several tools read the same project data, as `pyproject.toml` holds shared data beside
`[tool.<name>]`. Record kinds are the shared part.

## Requirement

- One data tree can hold chancellor's data, other tools' data and record data shared by several
  tools side by side, without one tool breaking another.
- Each tool's configuration, interface version and metadata are kept apart from every other tool's,
  and shared record data is kept apart from any one tool's settings.
- Chancellor never changes data another tool owns; what it does not own survives every write it
  makes.
- The name under which chancellor keeps its own data can be changed, so that chancellor can be
  embedded as a sub-module.

## Goals

- One YAML file can serve chancellor and other tools without either breaking the other.

## Stakeholders

- Other tools sharing the data tree.
- Consumers embedding chancellor as a sub-module.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

None.
