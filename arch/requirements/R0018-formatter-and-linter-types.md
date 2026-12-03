---
title: Formatter and Linter Are Configured by Type
id: R0018
addressed_by:
  - D0008
  - D0011
  - S0002
  - S0005
  - D0047
  - D0054
  - S0013
short_title: Formatter and Linter Types
description: >-
  Formatting and linting of rendered documents follow the project's own workflow: protonotary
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
data_hash: c1:sha256:827c0eef3b93d826292ea3b84c978cad28cde176930b8daf7cacb0a8924e974a
---

## Context

Markdown that lints clean is one project's workflow, not protonotary's business: another consumer
may emit HTML or use another checker.

## Requirement

- A project chooses how rendered documents are formatted and linted, from built-in choices or its
  own, without changing protonotary.
- Asking to lint without a configured linter fails, distinctly from a lint finding.
- Record content can never become part of a command protonotary runs.
- A linter is run, not trusted: what it reports is shown and is never part of what protonotary
  wrote.
- An agent runs external programs only with the user's permission.
- The line width is a setting, and a mismatch with the project's Markdown linter settings is
  reported.
- A document can be linted as it is rendered.

## Goals

- pymarkdownlnt and application-properties leave protonotary's runtime dependencies.

## Stakeholders

- Consuming projects with their own lint workflow.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

`builtin.shell` and `render --lint` exist since 0.1.0a1; `builtin.python` (D0008) and the execution
switch of the agent tools (D0054) are specified for 0.1.0a2.
