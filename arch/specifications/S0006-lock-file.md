---
title: Lock File and Document Input Hash
id: S0006
uuid: 82b5e1e7-3bd0-4425-bd33-1650993af8d2
addresses:
  - R0006
  - R0007
  - R0008
  - R0009
  - R0023
  - R0027
short_title: Lock File
description: >-
  Structure of the lock file and the digest parts of a document's `input_hash` that decide whether a
  document is rebuilt.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.1.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
  - version: 1.1.0
    date: '2026-12-03'
    description: '`explain` of the old ID after an ID change (D0058).'
data_hash: c1:sha256:5afe193745b4250b74d9ace237753aaca974572ba167b1d5f7f69b5f9290512e
---

## Context

The lock records what the last build saw, so the next build rebuilds exactly what changed and
`explain` can say why.

## Subject

- The lock file, `protonotary.lock` by default, and the digest parts it stores per document.
- Excluded: the rendered documents, which carry only their record's `data_hash`.

## Terms

- `data_hash`: the digest of a record's own canonical data.
- `input_hash`: the digest over all digest parts of one document.

## Specification

### Lock structure

```json
{
  "_api": {"kind": "protonotary_lock", "version": "0.3.0"},
  "renderer": "0.1.0",
  "environment": {"api": "c1:sha256:…", "config": "c1:sha256:…", "providers": "c1:sha256:…",
                "fingerprints": {"builtin.jkrenzer": "0.1.0"}},
  "providers": [{"name": "builtin.jkrenzer", "origin": "protonotary", "type": "code",
                 "fingerprint": "0.1.0", "kinds": ["decisions"]}],
  "degradations": [],
  "documents": {}
}
```

- The lock is JSON with sorted keys and two-space indentation, ending with a newline.
- In a write transaction the lock file is written last (S0012).
- `_api` is `{kind: protonotary_lock, version: "0.3.0"}`; the format version is SemVer (D0041), in
  major 0 (D0059).
- `renderer` is protonotary's distribution version stripped of its `.devN` and local `+<label>`
  parts, which is the release the build leads to (`0.1.0a3.dev2` is recorded as `0.1.0a3`); the
  renderer fingerprint also carries a digest of the package source, which covers changes between
  releases (D0015, D0017, D0031).
- `environment` holds the `api`, `config` and `providers` digests and the whole fingerprint map
  under `fingerprints`.
- `providers` lists the resolved provider set: name, origin, type `code` or `declarative`,
  fingerprint and contributed kinds.
- `degradations` lists each degradation of the build with code, subject and message; every
  degradation passes through one handler, which counts them for `--strict`.
- `documents` maps each output path to its ID, kind, part (`records` or `core_document`),
  `data_hash`, `input_hash`, digest `parts`, the digest of the bytes written as `output`, and its
  source data files.
- `cli_overrides` records the settings overridden with `--set` for the build (D0034).

### Record identity

Decided by the maintainer on 2026-12-03 (D0057, D0058).

- Each `documents` entry records the item's `uuid` next to its `id` (D0057, D0058); the entry of the
  snapshot, which belongs to no record, has `uuid` null.
- `uuid` is record data, so it enters the `data_hash` (D0058).
- An ID the lock knows that carries another `uuid` in the data is a break of contract and exits 2.
- An item the lock knows with a `uuid` and without one in the data exits 2 before any `uuid` is
  filled in; the message names the `uuid` to restore.
- Two items sharing a `uuid`, also across files and kinds, exit 2.
- An ID change that keeps the `uuid` is an edit: the old document becomes an orphan, the new one is
  written, and `explain` names the old and the new ID from either side (D0058).
- Without a usable lock only the format and duplicates are checked.
- A lock with a former `_api` version is ignored and everything is rebuilt (D0060).

### Digest parts

- `data`: the record's own `data_hash`.
- `refs`: per reference field, what its `depends` exposes of each target (`id`; `id`, file name and
  path; or those plus the target's data), every reference field present, empty when it holds none,
  plus the record's `Generated` fields, such as a core document's index context (D0032).
- A target's own references are neither exposed nor digested (D0033).
- `files`: bytes of hashed file refs.
- `templates`: source strings of every template reachable from the document's template. A computed
  template name cannot be followed; the build then records a `dynamic-template-reference`
  degradation.
- `meta`: the record-set version and the absolute-ID format (D0036, S0008).
- `config`: the digest of the whole validated `config/protonotary`, without the layout keys
  `include`, `loaders`, `kinds.<kind>.data`, `snapshot`, `lock` and `state`, and without `linter`
  (D0020).
- `api`: the data-tree format version and the renderer fingerprint: protonotary's version reduced to
  its release part, next to a digest of the package source in an editable install (D0031), the
  Python implementation and major.minor version, and the installed versions of the libraries that
  shape output (D0017).
- `providers`: one digest per build over the provider set and every fingerprint: providers,
  `data_model`, `model:<kind>`, `code:<address>` and `schema:<kind>` (D0018).

### Reading a lock

- A lock that cannot be read, or carries another `_api` version, is ignored and everything is
  rebuilt.
- A document is rebuilt when any stored part differs, is missing or carries an unknown digest tag.
- A tracked document whose inputs are current but whose file was edited on disk is `modified`:
  `build` rewrites it, and `build --check` reports it as drift. Until the write pipeline keeps
  backups (S0012), `build` overwrites the edit without a copy; from then on it stays recoverable
  from the backups of the last transactions.
- A document whose bytes differ from what protonotary wrote only in CRLF or LF line endings is
  unchanged: not drift, not rewritten, its line endings kept (D0053).
- Deleting the lock and building yields the same documents as an incremental build.
- A document in the lock that no record produces any more is an orphan: removed when the file is
  still what protonotary wrote, reported and kept otherwise.
- The document paths of an unusable lock are read best effort; those still on disk are reported as
  orphans and never deleted (D0035).
- A file in a kind's output folder named like a record of that kind and unknown to the plan and the
  lock is untracked: `build` warns and keeps it, and `doctor` reports it as a problem and exits 1
  (D0035).

## Conformance

- `tests/test_build.py` covers cold and incremental builds, `explain` and degradations.
- This repository: `protonotary build --check` after deleting `arch/protonotary.lock` reports no
  changed document.

## References and Links

- **Governing decision**:
  - [D0003: Coarse Environment Digest](../decisions/D0003-coarse-environment-digest.md)
  - [D0018: Whole-Set Provider Part](../decisions/D0018-whole-set-provider-part.md)
  - [D0017: Editable Install Detected](../decisions/D0017-editable-install-detected.md)
  - [D0020: Config Digest by Protonotary](../decisions/D0020-config-digest-by-protonotary.md)
  - [D0032: Reference Dependencies](../decisions/D0032-reference-dependencies.md)
  - [D0035: Unvouched Documents Kept](../decisions/D0035-unvouched-documents-kept.md)
  - [D0053: Portable Documents](../decisions/D0053-portable-documents.md)
  - [D0057: Stable Record UUIDs](../decisions/D0057-stable-record-uuids.md)
  - [D0058: Record UUID Details](../decisions/D0058-record-uuid-details.md)
  - [D0059: API Versions in Major Zero](../decisions/D0059-api-versions-in-major-zero.md)

## Notes

The `files` part digests an empty list until a marker for hashed file refs exists.
