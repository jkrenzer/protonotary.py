---
title: Assign Record UUIDs Through Propose and Check Them Against the Lock
id: D0058
addresses:
  - R0027
short_title: Record UUID Details
description: >-
  Proposed: records and core documents carry a lowercase `uuid`; `propose` and `build` assign
  missing ones and write them into the data; the lock pairs each ID with its `uuid`, and a changed,
  removed or duplicate `uuid` exits 2.
tags: []
author: jkrenzer
date: '2026-12-03'
state: proposed
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:5dfa2dbfa2514308a5f2bb0e413322f5fb2302582a46c1cad7bcec07bfa9e928
---

## Context

D0057 fixes the `uuid` field, UUID4 assignment, its record in the lock and the error on a change. It
leaves open which models count as leaf models, who writes an assigned UUID into the data, whether
the field enters the digests, how existing projects get their UUIDs, what counts as a change, the
format and the exit code. `build` writes only documents and the lock today; `propose <kind> <INPUT>`
also writes data.

## Decision

- Scope: every record and core document of every kind has `uuid`; the field is declared on
  protonotary's record base models, so provider kinds and supplied models inherit it (D0030). Nested
  values, such as revisions, references, clauses and rule sets, have none.
- Format: the canonical lowercase hyphenated form of 36 characters; any UUID version is accepted as
  input, protonotary generates version 4; another spelling (upper case, braces, `urn:uuid:`) fails
  validation.
- Assignment: an item without `uuid` is new. Every form of `propose` assigns it a UUID4 and stages
  the data file with it, written through `model_save`, in the same change set as the documents
  (S0012, "Data write-back"); `build`, being `propose` and `apply` in one process, writes it into
  the data file too. Reading operations such as `render` assign none.
- `build --check` reports an item without `uuid` as drift, exit 3.
- Digest: `uuid` is record data; it enters the `data_hash` and the front matter, so assigning it
  rebuilds the item's documents once.
- Lock: each `documents` entry records the item's `uuid` beside its `id`; the lock format version
  rises to `3.0.0`, once together with the `datasets` part of D0043 when both land in one release.
- Change: exit 2, record data invalid, when an ID the lock knows carries another `uuid` (edited),
  when an item the lock knows with a `uuid` has none in the data (removed; the message names the
  `uuid` to restore), or when two items share a `uuid`, also across files and kinds (duplicated).
- An ID change that keeps the `uuid` is accepted: the old document becomes an orphan, the new one is
  written, and `explain` names the old and the new ID.
- A record deleted leaves the lock with the build that deletes it; added again later with a new
  `uuid` it is a new item. Deleted and added again with the same ID and a new `uuid` within one
  build, it is a change and fails.
- Without a usable lock only the format and duplicates are checked.
- Migration: no separate command. The first `build` or `propose` of the release treats every item
  without `uuid` as new and assigns all UUIDs in one change set; this repository's `arch/` is
  migrated by a reviewed `propose` and `apply`.
- Results: `RenderedRecord`, `get_record` and `list_records` carry `uuid` (S0013); looking up or
  referring to records by `uuid` is not part of this decision.
- The documentation says never to edit a `uuid`, and to drop it when copying a record.

## Alternatives Considered

- Every pydantic model, nested values included, or addressable nested values such as clauses: not
  proposed, because nothing refers to them from outside and the data would grow.
- `build` refusing an item without `uuid` with exit 2, and only `propose` assigning: not proposed,
  because every hand-written record would need a second step.
- Assigning in memory or in the lock only: not proposed, because the identity would not be in the
  data and would be lost with the lock.
- `uuid` outside the `data_hash` and the front matter: not proposed, because a document would then
  not show its identity.
- UUID5 derived from the project and the ID for existing items: not proposed, because D0057 names
  UUID4 and the ID is what may change.
- Restoring a removed `uuid` from the lock silently: not proposed, because D0057 makes every change
  an error.
- Normalising other spellings on load: not proposed, because a written value would differ from the
  data.
- Exit 1, or a new exit code, for a changed `uuid`: not proposed, because a changed `uuid` is
  invalid record data (S0005).

## Consequences

- `build` writes data files, not only documents and the lock, when items lack `uuid`.
- An item whose ID changes and whose `uuid` is removed in the same edit looks new; the lock cannot
  tell.
- Adopting the release rebuilds every document once.

## References and Links

- **Decision**:
  - [D0057: Stable Record UUIDs](../decisions/D0057-stable-record-uuids.md)
- **Related decisions**:
  - [D0023: One Write Path](D0023-one-write-path.md)
  - [D0030: Root Models by Inheritance](D0030-root-models-by-inheritance.md)
  - [D0043: Datasets in Templates](D0043-datasets-in-templates.md)
  - [D0047: Operation Effect Classes](D0047-operation-effect-classes.md)
- **Specifications**:
  - [S0005: Exit Codes](../specifications/S0005-exit-codes.md)
  - [S0006: Lock File](../specifications/S0006-lock-file.md)
  - [S0007: Built-In Record Kinds](../specifications/S0007-built-in-record-kinds.md)
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)

## Notes

Recorded by the architecture recorder on 2026-12-03 as recommendations on the points D0057 leaves
open; not yet decided by the maintainer.
