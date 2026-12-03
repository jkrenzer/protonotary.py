---
title: Use SemVer 2.0.0 for Record Revisions and the Record Set
id: D0037
uuid: da40c9a9-6eb3-44cf-865c-46e217830800
addresses:
  - R0024
short_title: SemVer for Records
description: >-
  This project versions every record revision and the record set with SemVer 2.0.0, writes absolute
  IDs as `<version>:<id>`, and starts the record set at `0.1.0`.
tags: []
author: jkrenzer
date: '2026-10-30'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:7c8c4dc848462c6060d4aa17ccdcde8c7ab92b077568383b94c4b0b86669abf4
---

## Context

R0024 asks for a decided versioning scheme. The records already write their revision versions as
MAJOR.MINOR.PATCH, and protonotary's own releases follow PEP 440 numbers of the same shape.

## Decision

- Every record revision and the record set use Semantic Versioning 2.0.0.
- The absolute ID format is `<version>:<id>`, for example `0.1.0:D0017`.
- The record set starts at version `0.1.0`.
- The repository configures the scheme `semver` once protonotary supports it.

## Alternatives Considered

- PEP 440 versions, as for protonotary's distribution: not chosen, because SemVer states what each
  component means for a reader.

## Consequences

- Commit messages, code comments, tests and documentation refer to records as `<version>:<id>`.

## References and Links

- **Specification**:
  - [S0010: SemVer Versions and Absolute IDs](../specifications/S0010-semver-versions-and-absolute-ids.md)
- **Semantic Versioning 2.0.0**:
  - [semver.org/spec/v2.0.0](https://semver.org/spec/v2.0.0.html)
- **Related decision**:
  - [D0041: SemVer Files, PEP 440 Package](D0041-semver-files-pep-440-package.md)

## Notes

None.
