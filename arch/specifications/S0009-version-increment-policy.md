---
title: Increment Policy for Record Revisions and the Record Set
id: S0009
uuid: 9bbb977f-3e7d-46be-be8d-5fcce93b4d2e
addresses:
  - R0024
short_title: Version Increment Policy
description: >-
  When this project increments a record's revision version and the record-set version, and by which
  category.
tags: []
author: jkrenzer
date: '2026-10-30'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:2411606568560d8abc2e8c80eae8291ff47fd27cb84b7b4b81fd1604d2894e87
---

## Context

The rules apply to this project's records and record set under SemVer (S0010).

## Subject

- Increments of record revision versions and of the record-set version in this project.
- Excluded: the format of versions (S0010) and how protonotary validates them (S0008).

## Terms

- Category: MAJOR, MINOR or PATCH.
- Published state: the records as released with a protonotary version whose normal or pre-release
  version was incremented (D0015).
- Batch: the record changes between two published states.

## Specification

### Published states

- Increments mark published states. A version is incremented when a change is first published,
  meaning released with an incremented normal or pre-release version (D0015), not for each edit or
  commit made while working.
- Commits, also to the shared history, and releases whose version differs from the last only in
  build metadata publish nothing; the versions stay as they are.
- A release is made with commitizen (`cz bump`), directly or through the poe release tasks (D0041);
  untagged development versions, PEP 440 `.devN`, publish nothing (D0015).
- All changes between two published states are folded into a single increment, chosen by the highest
  category among them.
- Published versions therefore follow each other without gaps.

### MAJOR

MAJOR applies when an absolute ID would now lead a reader astray.

- A record is removed, or its ID is reused for different content.
- An accepted record's meaning is reversed or contradicted: a decision reversed, an obligation
  dropped or inverted.
- A requirement or specification is narrowed so that conforming work no longer conforms.

### MINOR

MINOR applies when content is added or firmed up without invalidating what an absolute ID said.

- A new record.
- A new obligation, alternative, consequence or clause.
- A state change that commits further, such as `proposed` to `accepted`.
- A record marked `superseded` or `deprecated` while kept.

### PATCH

PATCH applies to corrections that do not change meaning.

- Typos, wording, formatting, links, dates, tags, metadata and revision-history fixes.

### No increment

- Re-rendered documents whose record data is unchanged, after a template, formatter, protonotary or
  library upgrade.
- Layout changes: moving records between data files, `include`, `kinds.<kind>.data`, output folders.
- Configuration, lock and provider changes.
- A record's revision adds no record-set increment of its own; the coupling rules decide.

### Coupling

- A record's own revision version follows the same rules, applied to that record.
- A new record's first revision is `1.0.0` when the record is accepted and `0.1.0` when it is
  proposed.
- The record-set version moves by the highest category among the record changes since the last
  record-set version.
- Between two published states, the record set makes one increment, by the highest category among
  the record changes.

### Initial development

- While the major version is 0, MAJOR-category changes increment MINOR and all others PATCH.
- The record set goes to `1.0.0` together with protonotary's first final release.
- A version never goes back; a released `<version>:<id>` stays valid in history.

## Conformance

- Reviewers check each batch's increment against these rules; no tool checks the category.

## References and Links

- **Governing decision**:
  - [D0038: Version Increment Policy](../decisions/D0038-version-increment-policy.md)
  - [D0015: Versions Freeze at Releases](../decisions/D0015-versions-freeze-at-releases.md)

## Notes

None.
