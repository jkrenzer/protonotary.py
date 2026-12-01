---
title: Model Generation and Check Commands Run From Protonotary and in Hooks
id: R0017
addressed_by:
  - D0007
short_title: Generator and Hooks
description: >-
  Projects that generate models from schemas get the same documented generation for every consumer,
  and ready-made hooks for it and for the check commands.
tags:
  - area: tooling
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:25e0d062047f36d705971d430abfca4f4b56ae6971ac20c350b3ccc99c66c0be
---

## Context

Settings that make generated models reproducible should live in one place, and a project should keep
its documents in step with the data before a commit lands.

## Requirement

- Generating models from a schema runs through protonotary, with the same settings for every
  consumer.
- Every generation setting is documented next to the generator's own option; a setting changed
  without its documentation is a defect.
- Generating twice from the same input gives the same output.
- Generation and the check commands run as pre-commit hooks on staged files without hook scripts of
  the consumer's own; they exit non-zero on a difference and write nothing unexpected.

## Goals

- A consumer adds a `repo:` line instead of writing hook scripts.

## Stakeholders

- Schema-first projects and their CI.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

Not built yet.
