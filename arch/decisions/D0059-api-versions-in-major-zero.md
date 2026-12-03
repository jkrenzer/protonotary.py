---
title: Keep Every File Format Version in Major Zero Before Protonotary 1.0.0
id: D0059
uuid: 8a2cbcd7-b31e-4f1f-8811-7727425d36db
addresses:
  - R0024
short_title: API Versions in Major Zero
description: >-
  Every `_api` version moves to major 0: data tree and lock to `0.2.0`, provider manifest to
  `0.1.0`; record identity is the step to `0.3.0`, and files declaring a former version are refused.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:65b81b3abb3d8520e14db9e21c25c007cd7561828345fa3e80230fb73c993d40
---

## Context

File format versions are SemVer (D0041). Before 0.1.0a2 the data tree and the lock declare `_api`
version `2.0.0` and a provider manifest `1.0.0`, although no release of protonotary is 1.0.0 yet and
the package has no users. Record identity (D0057, D0058) changes the data tree and the lock again in
0.1.0a2.

## Decision

- "As we are in the major version 0, alpha of first release and this package is not used by anyone
  right now, we should have the API also have major 0 version and deliberately take the step to 0.3
  then." (maintainer, 2026-12-03)
- All `_api` versions move to major 0: the data tree and the lock from `2.0.0` to `0.2.0`, the
  provider manifest from `1.0.0` to `0.1.0` (maintainer, 2026-12-03).
- The record-identity change (D0057) is the deliberate step to `0.3.0` for the data tree and the
  lock (maintainer, 2026-12-03); 0.1.0a2 releases them as `0.3.0`.
- Files still declaring `2.0.0` are refused (maintainer, 2026-12-03); D0060 decides how this applies
  to each file.
- Protonotary's own `arch/` and `protonotary.yaml` are migrated in the same change.

## Alternatives Considered

- Keeping `2.0.0` and `1.0.0` and stepping to `3.0.0` for record identity: not chosen by the
  maintainer, because "It will be puzzling for a user when we start into v1.0.0 with the software
  and some APIs are already at high majors."
- Reading former versions and migrating them on load: not chosen, because nobody uses the package
  yet.

## Consequences

- A project written for 0.1.0a1 has to change its declared version by hand.
- The lock's next format change after `0.3.0`, such as the `datasets` part of D0043, raises it again
  within major 0.

## References and Links

- **Related decisions**:
  - [D0041: SemVer Files, PEP 440 Package](D0041-semver-files-pep-440-package.md)
  - [D0057: Stable Record UUIDs](D0057-stable-record-uuids.md)
  - [D0058: Record UUID Details](D0058-record-uuid-details.md)
  - [D0060: UUID and Version Refusals](D0060-uuid-and-version-refusals.md)
- **Specifications**:
  - [S0001: Provider Manifest](../specifications/S0001-provider-manifest.md)
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0006: Lock File](../specifications/S0006-lock-file.md)

## Notes

The maintainer stated the principle on 2026-12-03; the coordinator read it as the version numbers
above, and the maintainer confirmed that reading and the refusal on the same day. Planned for
0.1.0a2; not implemented yet.
