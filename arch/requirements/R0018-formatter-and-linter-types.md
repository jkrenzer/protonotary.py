---
title: Formatter and Linter Are Configured by Type
id: R0018
addressed_by:
  - D0008
  - D0011
  - S0002
  - S0005
  - D0047
short_title: Formatter and Linter Types
description: >-
  Formatting and linting of rendered documents follow the project's own workflow: chancellor
  hard-wires neither, and reports what the linter finds.
tags:
  - area: formatting
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:c55ab909e44ef5e99664f9632858a557c6255f4e24de99c999e444d5e616c985
---

## Context

Markdown that lints clean is one project's workflow, not chancellor's business: another consumer may
emit HTML or use another checker.

## Requirement

- A project chooses how rendered documents are formatted and linted, from built-in choices or its
  own, without changing chancellor.
- Asking to lint without a configured linter fails, distinctly from a lint finding.
- Record content can never become part of a command chancellor runs.
- A linter is run, not trusted: what it reports is shown and is never part of what chancellor wrote.
- An agent runs external programs only with the user's permission.
- The line width is a setting, and a mismatch with the project's Markdown linter settings is
  reported.
- A document can be linted as it is rendered.

## Goals

- pymarkdownlnt and application-properties leave chancellor's runtime dependencies.

## Stakeholders

- Consuming projects with their own lint workflow.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

`builtin.shell` and `render --lint` exist since 0.1.0a1; `builtin.python` is planned for 0.1.0a2.
