---
title: Fail on Missing UUIDs With Exit 2 Under Check Options and Refuse Former Formats by File
id: D0060
uuid: d9091560-cf2f-4ddf-8b39-36c73fcd5b58
addresses:
  - R0024
  - R0027
short_title: UUID and Version Refusals
description: >-
  `build --check`, `build --strict` and `check_project` exit 2 on an item without `uuid`, naming
  `propose` and `build`; a data file or provider manifest with a former `_api` version exits 1, a
  former lock is ignored.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:d7a6be4f03d9891963f43146f110d6673246f7a7435ac3501811673c9324dd6e
---

## Context

D0058 lets a plain `build` fill in missing UUIDs and makes `build` fail under `--check`, `--strict`
or a comparable option; it leaves open which options are comparable and the exit code. D0059 refuses
files still declaring `2.0.0`; the data tree and the lock declare `2.0.0`, a provider manifest
`1.0.0`, and today a lock with another `_api` version is ignored and everything rebuilt (S0006).

## Decision

- The options that expect complete mandatory data are `build --check` and `build --strict`, alone or
  together, and the agent tool `check_project`, which is `build --check` (S0013). `doctor` reports
  each item without `uuid` as a record-data problem.
- `apply` fills in nothing; it writes only what its proposal staged, and `propose` has filled in the
  UUIDs already.
- `render` and `lint` validate an input without `uuid` and render it without one, because `propose`
  fills it in when the record enters the data.
- The failure exits 2, record data invalid, because the data and not the output is incomplete;
  `--strict` alone has no drift to report. The message names the items, up to ten, their count, and
  the commands `protonotary propose` with `protonotary apply`, or `protonotary build`.
- A data file declaring `_api.protonotary.version` `2.0.0`, and a provider manifest declaring
  `1.0.0`, exit 1, configuration, as any other unknown version does today; the message names the
  version this release reads and says that the format moved to major 0 (D0059).
- A lock declaring `2.0.0` is ignored and everything is rebuilt, as for any other `_api` version
  (S0006), because protonotary writes the lock itself and an old lock holds no `uuid` to check
  against.
- Accepted as proposed by the maintainer, 2026-12-03.

## Alternatives Considered

- Exit 3, drift, under `--check`: not chosen, because `--strict` alone is no check and one code for
  both is simpler for scripts.
- Refusing a former lock with exit 1: not chosen, because the user would delete it by hand to reach
  the same rebuild.
- `apply` filling in missing UUIDs: not chosen, because it would write what nobody reviewed.

## Consequences

- CI that runs `build --check` exits 2, not 3, until the project's UUIDs are filled in.

## References and Links

- **Decisions**:
  - [D0058: Record UUID Details](D0058-record-uuid-details.md)
  - [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md)
- **Specifications**:
  - [S0005: Exit Codes](../specifications/S0005-exit-codes.md)
  - [S0006: Lock File](../specifications/S0006-lock-file.md)
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)

## Notes

Recommended by the architecture recorder; the maintainer accepted all points as proposed on
2026-12-03. Planned for 0.1.0a2; not implemented yet.
