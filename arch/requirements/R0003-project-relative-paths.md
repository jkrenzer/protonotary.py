---
title: Paths Resolve Against the Consuming Project and Never Into Another Repository
id: R0003
addressed_by:
  - S0002
short_title: Project-Relative Paths
description: >-
  Chancellor resolves paths against the consuming project and keeps them inside it, and nothing it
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
data_hash: c1:sha256:01b9b9e7303880f34ebb7bd03768bfadd28b5594285517e5a8ada5d52f201f4f
---

## Context

A tool installed as a package must not resolve paths against its own location, and guidance it
publishes must not point into a repository the reader does not have.

## Requirement

- Running chancellor from any folder of a project finds the same project root, wherever chancellor
  itself is installed; chancellor's own installation never takes part in path resolution.
- When several project root markers lie above the data file, the nearest one wins; this has a test
  of its own.
- Configured paths resolve inside the project; a path or symlink escaping it is an error with a
  clear message.
- Stored paths read the same on every platform.
- The published JSON schemas and built-in templates contain no path into another repository.

## Goals

- Running chancellor from any folder of a project gives the same result.

## Stakeholders

- Consuming projects, whose locks and documents must not depend on where chancellor is installed.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

None.
