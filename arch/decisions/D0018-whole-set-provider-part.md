---
title: Rebuild Every Document After a Provider Change
id: D0018
uuid: f963344d-457b-4fa1-a072-8dbb29993f94
addresses:
  - R0008
  - R0006
short_title: Whole-Set Provider Part
description: >-
  The providers part is one digest per build over the provider set and every fingerprint, so any
  provider change rebuilds every document.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:1ce65ea4d7e2076aac4fc8a89fd7fdebb247f69b6c37d2973f71822b16db642e
---

## Context

Rebuilding only the documents a changed provider feeds needs a per-document map of which provider
fed what, and that map is easy to get wrong. A needless rebuild is cheaper than a stale document
(D0003).

## Decision

- The `providers` part is one digest per build over the provider set and every fingerprint:
  providers, `data_model`, `model:<kind>`, `code:<address>` and `schema:<kind>`.
- The lock stores the whole fingerprint map, and `explain` names the entries that differ.
- The fingerprint of a dataset's model is digested in the `datasets` part of the documents that
  reach the dataset, not in the `providers` part, so a change of it rebuilds only those documents
  (D0043).

## Alternatives Considered

- A per-document provider part that rebuilds only the documents a changed provider feeds: first
  implemented, then reversed for simplicity.

## Consequences

- Any change of a provider or model rebuilds every document protonotary owns; the loaders of D0034
  join the providers part. A dataset's model is the exception (D0043).
- Lock entries carry no per-document list of feeding providers; the lock format version is `2.0.0`
  (D0041). From 0.1.0a2 the lock's format version is `0.3.0` (D0059).

## References and Links

- **Related decisions**:
  - [D0043: Datasets in Templates](D0043-datasets-in-templates.md)

## Notes

None.
