---
title: Use SemVer in Chancellor's Files and PEP 440 for the Python Package
id: D0041
addresses:
  - R0024
short_title: SemVer Files, PEP 440 Package
description: >-
  Every version written in chancellor's files and records follows SemVer 2.0.0; the Python package
  follows PEP 440, with a one-to-one mapping of pre-release spellings.
tags: []
author: jkrenzer
date: '2026-11-04'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-04'
    description: Initial record.
data_hash: c1:sha256:8a1f0d0e4ffed7d21a141174593e4249026a8fcda86029b14d2dfdf05314375f
---

## Context

Records, the record set and the project's files are versioned with SemVer (D0037). Python packaging
tools, such as pip, Poetry and PyPI, accept and order versions only by PEP 440 and rewrite a SemVer
pre-release such as `0.1.0-alpha.1` to `0.1.0a1`. A reader who meets both spellings would wonder
whether they are two versions.

## Decision

- All of chancellor's files and records use SemVer 2.0.0 for their versions.
- File format versions are SemVer as well: the lock's `_api.version` is `2.0.0`, like the data
  tree's.
- The Python package uses PEP 440, for compatibility with Python packaging tools.
- The two map one to one: PEP 440 `aN`, `bN` and `rcN` are SemVer `-alpha.N`, `-beta.N` and `-rc.N`,
  so `0.1.0rc1` is `0.1.0-rc.1`; a local label such as `+g1a2b3c` is build metadata.
- PEP 440 `.devN` versions have no SemVer counterpart; they are untagged development versions and
  freeze nothing (D0015).
- The documentation points out the two spellings and explains briefly why they differ.

## Alternatives Considered

- SemVer for the package as well: rejected, because Python packaging tools normalise or reject
  SemVer pre-release spellings.
- PEP 440 for the files and records as well: rejected, because SemVer states what each component
  means for a reader (D0037).

## Consequences

- A release appears as `0.1.0a1` on PyPI and as `0.1.0-alpha.1` in records; both name the same
  release.

## References and Links

- **Related decisions**:
  - [D0015: Versions Freeze at Releases](D0015-versions-freeze-at-releases.md)
  - [D0037: SemVer for Records](D0037-semver-for-records.md)
- **Version specifications**:
  - [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)
  - [PEP 440](https://peps.python.org/pep-0440/)

## Notes

None.
