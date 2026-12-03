---
title: Fill In Record UUIDs Through Propose and Build and Check Them Against the Lock
id: D0058
uuid: ee9d6079-86b0-4594-a2f6-5c2d9729874e
addresses:
  - R0027
short_title: Record UUID Details
description: >-
  Every record and core document carries a mandatory lowercase `uuid`; `propose` and a plain `build`
  fill in missing ones, the lock pairs each ID with its `uuid`, and a changed `uuid` is an error; a
  reference may name a record by its `uuid`.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.1.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
  - version: 1.1.0
    date: '2026-12-03'
    description: '`explain` of the old ID after an ID change.'
data_hash: c1:sha256:1d3e1adcd5b57807f97439e7fd11caf69e312c2c6869c50f916f7434e1c7ff00
---

## Context

D0057 fixes the `uuid` field, UUID4 assignment, its record in the lock and the error on a change.
The maintainer answered the points it leaves open on 2026-12-03: which models carry a `uuid`,
whether it is mandatory and who fills it in, how existing projects get theirs, what counts as a
change, the format, the exit code, the lock entry and the results. On the digest he asked for an
opinion: "uuid should be constant and set before the first hash is ever calculated. What is your
opinion?"

## Decision

- Release: 0.1.0a2 (maintainer, 2026-12-03).
- Scope: the record kinds, anything that has an ID which might change (maintainer, 2026-12-03):
  every record and core document of every kind has `uuid`. The field is declared on protonotary's
  record base models, so provider kinds and supplied models inherit it (D0030). Nested values, such
  as revisions, references, clauses and rule sets, have none.
- References: a reference field accepts a record's `uuid` besides its ID, because a `uuid` stays
  stable when IDs change (maintainer, 2026-12-03); this holds for the reference fields of the
  built-in kinds and for every `RecordRef` field, and a reference by `uuid` resolves to the record
  with that `uuid` (S0004).
- `uuid` is mandatory (maintainer, 2026-12-03). It is optional to the model and required by the
  project: a record without `uuid` validates, so `render` and `lint` accept such an input (D0060)
  and the JSON Schema does not list the field as required, while `build --check`, `build --strict`
  and `doctor` refuse an item of the data without it (maintainer, 2026-12-03, accepted as built).
- Assignment: `propose` fills in missing UUIDs, UUID4, and stages the data file with them in the
  same change set as the documents (S0012). `build` fills them in too and writes the data file in
  its transaction, unless `--check`, `--strict` or a comparable option that expects complete
  mandatory data is given; then it fails with an informative error naming the command that fills in
  missing UUIDs (maintainer, 2026-12-03). D0060 decides which options count as comparable and the
  exit code.
- The fill-in writes only the `uuid` keys into the data files: `model_save` decides the values, and
  only the keys whose saved value differs between the record without and with its new `uuid` are
  written, so derived defaults are not written back (maintainer, 2026-12-03, accepted as built).
- A record that `propose <kind> <INPUT>` replaces keeps its `uuid` when the input gives none; an
  input giving another `uuid` is a change of it (maintainer, 2026-12-03, accepted as built).
- Reading operations, such as `render`, assign none.
- Existing projects follow the same rule; there is no separate migration command (maintainer,
  2026-12-03). This repository's `arch/` is migrated with protonotary itself.
- Format: the canonical lowercase hyphenated form of 36 characters; any UUID version is accepted as
  input, protonotary generates version 4; another spelling (upper case, braces, `urn:uuid:`) fails
  validation (maintainer, 2026-12-03).
- Digest: `uuid` is record data; it enters the `data_hash` and the front matter, right after `id`,
  so assigning it rebuilds the item's documents once (recommended by the coordinator, recorded as
  the decision; see the notes; the position accepted as built by the maintainer, 2026-12-03).
- Lock: each `documents` entry records the item's `uuid` next to its `id` (maintainer, 2026-12-03);
  the lock format version is set by D0059.
- Change: the same ID or IDs with a changed `uuid` is an error and a break of contract; changing IDs
  and the like are edits (maintainer, 2026-12-03). It exits 2, record data invalid (maintainer,
  2026-12-03).
- An item the lock knows with a `uuid` and that has none in the data is checked before anything is
  filled in: it exits 2, and the message names the `uuid` to restore.
- Two items sharing a `uuid`, also across files and kinds, exit 2.
- An ID change that keeps the `uuid` is an edit: the old document becomes an orphan, the new one is
  written, and `explain` names the old and the new ID from either side: `explain` of the old ID,
  which only the lock knows, reports its document as an orphan and names the ID the same `uuid` has
  now; an ID neither the data nor the lock knows exits 1.
- A record deleted leaves the lock with the build that deletes it; added again later with a new
  `uuid` it is a new item. Deleted and added again with the same ID and a new `uuid` within one
  build, it is a change and fails.
- Without a usable lock only the format and duplicates are checked.
- Results: every result and agent tool result that names a record carries its `uuid`:
  `RenderedRecord`, `get_record` and `list_records` (S0013, S0014) (maintainer, 2026-12-03).
- The documentation says that `uuid` is stable, never to edit it, and to drop it when copying a
  record.

## Alternatives Considered

- Every pydantic model, nested values included, or addressable nested values such as clauses: not
  chosen, because nothing refers to them from outside and the data would grow.
- `uuid` optional, filled in on demand: not chosen by the maintainer, who made it mandatory.
- Only `propose` filling in UUIDs: not chosen; the maintainer lets `build` fill them in too.
- `build` filling in UUIDs also under `--check` or `--strict`: not chosen by the maintainer, because
  these options expect complete data.
- References by ID only: not chosen by the maintainer.
- Assigning in memory or in the lock only: not chosen, because the identity would not be in the data
  and would be lost with the lock.
- `uuid` outside the `data_hash` and the front matter: not chosen, because a document would then not
  show its identity.
- UUID5 derived from the project and the ID for existing items: not chosen, because D0057 names
  UUID4 and the ID is what may change.
- Restoring a removed `uuid` from the lock silently: not chosen, because D0057 makes every change an
  error.
- Normalising other spellings on load: not chosen, because a written value would differ from the
  data.

## Consequences

- `build` writes data files, not only documents and the lock, when items lack `uuid` (D0047, S0012).
- `build --check` in CI fails until every item has its `uuid`.
- An item whose ID changes and whose `uuid` is removed in the same edit looks new; the lock cannot
  tell.
- Adopting the release rebuilds every document once.

## References and Links

- **Decisions**:
  - [D0057: Stable Record UUIDs](D0057-stable-record-uuids.md)
  - [D0059: API Versions in Major Zero](D0059-api-versions-in-major-zero.md)
  - [D0060: UUID and Version Refusals](D0060-uuid-and-version-refusals.md)
- **Related decisions**:
  - [D0023: One Write Path](D0023-one-write-path.md)
  - [D0030: Root Models by Inheritance](D0030-root-models-by-inheritance.md)
  - [D0043: Datasets in Templates](D0043-datasets-in-templates.md)
  - [D0047: Operation Effect Classes](D0047-operation-effect-classes.md)
- **Specifications**:
  - [S0004: Extension Interfaces](../specifications/S0004-extension-interfaces.md)
  - [S0005: Exit Codes](../specifications/S0005-exit-codes.md)
  - [S0006: Lock File](../specifications/S0006-lock-file.md)
  - [S0007: Built-In Record Kinds](../specifications/S0007-built-in-record-kinds.md)
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)
  - [S0012: Write Pipeline](../specifications/S0012-write-pipeline.md)
  - [S0013: MCP Server and Agent Tools](../specifications/S0013-mcp-server-and-agent-tools.md)
  - [S0014: Structured CLI Mode](../specifications/S0014-structured-cli-mode.md)

## Notes

Decided by the maintainer on 2026-12-03, apart from the digest. On the digest the maintainer asked
for an opinion; the coordinator recommended including `uuid`, because it is record data shown in the
front matter and, being constant, costs one rebuild at migration only, while the lock check gives
the specific error. That recommendation is recorded as the decision; the maintainer may still
overrule it. Implemented for 0.1.0a2. The maintainer accepted as built, on 2026-12-03, four points
the implementation settled: the field optional to the model, the `uuid` kept by a replacing
`propose`, the fill-in writing only the `uuid` keys, and the front-matter position. The `uuid` in
the agent tool results is implemented with the MCP server (S0013). Revision 1.1.0, `explain` of the
old ID, was recommended and accepted by the maintainer on 2026-12-03.
