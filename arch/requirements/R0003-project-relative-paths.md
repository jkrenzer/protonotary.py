---
title: Paths Resolve Against the Consuming Project and Never Into Another Repository
id: R0003
uuid: 6556f4cc-1586-4a31-8ffe-82ae55784c75
addressed_by:
  - S0002
  - D0051
  - D0053
  - D0061
  - D0062
short_title: Project-Relative Paths
description: >-
  Protonotary resolves paths against the consuming project and keeps them inside it, and nothing it
  publishes points into another repository.
tags:
  - area: paths
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:015d006bb3ce0079f80d1ac8cb7355c04a625f3be92013d002e2bdcb69a88cfa
---

## Context

A tool installed as a package must not resolve paths against its own location, and guidance it
publishes must not point into a repository the reader does not have.

## Requirement

- Running protonotary from any folder of a project finds the same project root, wherever protonotary
  itself is installed; protonotary's own installation never takes part in path resolution.
- When several project root markers lie above the data file, the nearest one wins; this has a test
  of its own.
- Configured paths resolve inside the project; a path or symlink escaping it is an error with a
  clear message.
- Stored paths read the same on every platform.
- The published JSON schemas and built-in templates contain no path into another repository.

## Goals

- Running protonotary from any folder of a project gives the same result.

## Stakeholders

- Consuming projects, whose locks and documents must not depend on where protonotary is installed.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

D0061 (implemented for 0.1.0a2) makes protonotary's own data file the preferred root marker by
default, so it is the nearest marker; the requirement text is unchanged.
