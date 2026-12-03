---
title: Use SemVer in Protonotary's Files and PEP 440 for the Python Package
id: D0041
uuid: 269a045b-6cce-44ce-865c-e0aafecceba4
addresses:
  - R0024
short_title: SemVer Files, PEP 440 Package
description: >-
  Every version written in protonotary's files and records follows SemVer 2.0.0; the Python package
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
data_hash: c1:sha256:36f0185435555d41cd76fc053759a791f8916de5977f6919680172bc4c618355
---

## Context

Records, the record set and the project's files are versioned with SemVer (D0037). Python packaging
tools, such as pip, Poetry and PyPI, accept and order versions only by PEP 440 and rewrite a SemVer
pre-release such as `0.1.0-alpha.1` to `0.1.0a1`. A reader who meets both spellings would wonder
whether they are two versions.

On 2026-11-28 the maintainer asked to "use comittizen for conventional commits, releases and
changelog generation if possible" and chose that commitizen replaces both bump-my-version and
conventional-pre-commit.

## Decision

- All of protonotary's files and records use SemVer 2.0.0 for their versions.
- File format versions are SemVer as well: the lock's `_api.version` is `2.0.0`, like the data
  tree's. From 0.1.0a2 every file format version is in major 0 (D0059).
- The Python package uses PEP 440, for compatibility with Python packaging tools.
- The two map one to one: PEP 440 `aN`, `bN` and `rcN` are SemVer `-alpha.N`, `-beta.N` and `-rc.N`,
  so `0.1.0rc1` is `0.1.0-rc.1`; a local label such as `+g1a2b3c` is build metadata.
- PEP 440 `.devN` versions have no SemVer counterpart; they are untagged development versions and
  freeze nothing (D0015).
- The documentation points out the two spellings and explains briefly why they differ.
- commitizen checks commit messages, raises protonotary's version and writes the changelog; it
  replaces bump-my-version and conventional-pre-commit (maintainer, 2026-11-28).
- `cz bump` writes the release tag and updates `CHANGELOG.md`; the release workflow creates a GitHub
  Release from the tag.
- Right after a release tag, protonotary's own `arch/` is rebuilt with the version of the next
  release, the one later commits lead to, and the refreshed lock is committed as
  `chore(arch): refresh lock`, because the lock records the renderer release (R0023) (maintainer,
  2026-11-28).

## Alternatives Considered

- SemVer for the package as well: rejected, because Python packaging tools normalise or reject
  SemVer pre-release spellings.
- PEP 440 for the files and records as well: rejected, because SemVer states what each component
  means for a reader (D0037).

## Consequences

- A release appears as `0.1.0a1` on PyPI and as `0.1.0-alpha.1` in records; both name the same
  release.
- A release is described in `CHANGELOG.md` and in a GitHub Release generated from the same commits.

## References and Links

- **Related decisions**:
  - [D0015: Versions Freeze at Releases](D0015-versions-freeze-at-releases.md)
  - [D0037: SemVer for Records](D0037-semver-for-records.md)
  - [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md)
- **Version specifications**:
  - [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)
  - [PEP 440](https://peps.python.org/pep-0440/)
- **Release tool**:
  - [Commitizen](https://commitizen-tools.github.io/commitizen/)

## Notes

The maintainer accepted the after-tag lock refresh on 2026-11-28; its revisit, first planned for
0.1.0a2, was moved to 0.1.0a3 on 2026-12-02. The project was named chancellor until 2026-12-01 and
renamed to protonotary before its first release, because its old name was taken on PyPI; the
maintainer decided: "Then we take `protonotary` as new name."
