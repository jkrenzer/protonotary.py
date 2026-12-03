---
title: Freeze Versions Only at Releases That Increment the Normal or Pre-release Version
id: D0015
uuid: 5e4f880e-b0cb-4ec9-9161-b3a68bef85c9
addresses:
  - R0024
short_title: Versions Freeze at Releases
description: >-
  Protonotary's version and the document versions stay the same across commits and are frozen only
  by a release that increments the SemVer normal version or pre-release version; a change in build
  metadata alone never requires a new document version.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:275aba1b9e1b049f50098b00a0d5a77c026176a1486c0436e8e29733f6810a43
---

## Context

Work on a branch produces many commits, and versioning tools append the commit to the version as
build metadata. A document version that moved with every commit would mark states that promise
nothing. `protonotary.api` is documented as the public surface, so a release that freezes a version
says something about that surface.

The terms follow Semantic Versioning 2.0.0: the normal version is MAJOR.MINOR.PATCH; a pre-release
version follows a hyphen, as in `0.1.0-alpha.1`; build metadata follows a plus sign, as in
`0.1.0a2.dev3+g1a2b3c`, and is ignored when versions are compared for precedence. Protonotary's
distribution writes the same versions in PEP 440 spelling.

## Decision

- While work goes on, on a branch or in the shared history, and no new version of the software is
  released, protonotary's released version stays the same however many commits are made, and so do
  the document versions, meaning the record revision versions and the record-set version.
- A version is frozen only by a release with an incremented SemVer version: an increment of the
  normal version or of the pre-release version, such as `rc.1` or `beta.2`, raised with commitizen
  (`cz bump`) and marked by the release tag it writes. A frozen version's content does not change;
  later changes belong to the next version.
- commitizen is the normative way to raise protonotary's version, directly with `cz bump` or through
  the poe release tasks (D0041); dynamic versioning derives the package version from the tag it
  writes.
- Commits and releases whose version differs only in build metadata, the commit hash, do not require
  a new document version: they serve continuous development and give no guarantee on the API.
- Untagged development versions, PEP 440 `.devN` with or without the local label `+g<hash>`, are
  continuous development and freeze nothing. A commit to `main` without a release tag freezes
  nothing.
- Development builds get no tags; dynamic versioning derives their `.devN` suffix and commit hash
  from the distance to the last release tag.
- PEP 440 spellings map to SemVer terms one to one (D0041): `0.1.0a1` is the pre-release
  `0.1.0-alpha.1`, `0.1.0b2` is `0.1.0-beta.2`, `0.1.0rc1` is `0.1.0-rc.1`, and the local version
  label in `0.1.0a2.dev3+g1a2b3c` is build metadata.
- `protonotary.api` is documented as the public surface.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Example: commits on a branch while protonotary's version is 0.1.0 keep protonotary at 0.1.0 and
  leave every document version as it is.
- Example: the release 0.1.0-alpha.1, PEP 440 `0.1.0a1`, freezes that version; the documents are
  published with the versions they carry at that release, and later changes go into the next
  release, such as 0.1.0-alpha.2 or 0.1.0.
- Example: `0.1.1.dev2+g1a2b3c` and `0.1.1.dev2+g4d5e6f` differ only in build metadata; neither
  requires a new document version.
- Example: three commits after the release tag `v0.1.0a1`, a build is versioned
  `0.1.0a2.dev3+g1a2b3c`; it is a development version, freezes nothing and gets no tag, and every
  document version stays as released with `0.1.0a1` until `0.1.0a2` is released with `cz bump`.
- Precedence follows SemVer: 0.1.0-alpha.1 < 0.1.0-alpha.2 < 0.1.0-beta.1 < 0.1.0-rc.1 < 0.1.0, and
  a pre-release never outranks its normal version.
- Record revisions and the record-set version are incremented at these releases only, by the rules
  of S0009.
- Under 0.x, breaking changes to `protonotary.api` remain possible before 1.0.

## References and Links

- **Increment policy**:
  - [S0009: Version Increment Policy](../specifications/S0009-version-increment-policy.md)
  - [D0038: Version Increment Policy](D0038-version-increment-policy.md)
- **Semantic Versioning 2.0.0**:
  - [semver.org/spec/v2.0.0](https://semver.org/spec/v2.0.0.html)
- **Related decision**:
  - [D0041: SemVer Files, PEP 440 Package](D0041-semver-files-pep-440-package.md)

## Notes

None.
