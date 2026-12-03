---
title: Give Every Leaf Model a Stable UUID That the Lock Guards
id: D0057
uuid: 61ebf80a-8fc1-4f47-805b-3ab1513bdbd0
addresses:
  - R0027
short_title: Stable Record UUIDs
description: >-
  Every leaf model has a `uuid` field for stable identity; a new item without one gets a UUID4, and
  the lock records it so that a change is an error.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:f8a6eb4003afc573544cc195359327fecdea5fbd5f19037dcdde335a40158c24
---

## Context

R0027 asks that a record's identity survive changes of document naming and of the ID format. The ID
and the file name both change in those cases, so neither can carry the identity. The maintainer
decided on 2026-12-03.

## Decision

- Use UUIDs in a `uuid` field on every leaf model to establish a stable identity (maintainer,
  2026-12-03).
- Assign a UUID4 if no `uuid` is given on a new item.
- Record `uuid` in the lock, and fail with an error if a change of it is detected on any item.
- The field is stable, and the documentation says so.

## Alternatives Considered

- Identity by record ID or by document file name: not chosen, because both change when document
  naming or the ID format changes (R0027).

## Consequences

- A record can be renumbered or renamed and still be recognised as the same record.
- The lock gains the `uuid` of each item, so its format changes.
- Every existing item needs a `uuid` once.

## References and Links

- **Specifications**:
  - [S0006: Lock File](../specifications/S0006-lock-file.md)
  - [S0007: Built-In Record Kinds](../specifications/S0007-built-in-record-kinds.md)
- **Details**:
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
  - [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md)

## Notes

Planned for 0.1.0a2 (maintainer, 2026-12-03); not implemented yet. The details, from the scope of a
leaf model to the exit code, are decided in D0058.
