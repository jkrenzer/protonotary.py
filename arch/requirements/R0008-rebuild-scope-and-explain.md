---
title: Environment Changes Rebuild Conservatively and Explain Why
id: R0008
uuid: 5bd58778-a94d-433b-afd2-51c9edc6282a
addressed_by:
  - D0003
  - D0018
  - D0020
  - D0032
  - D0033
  - S0006
short_title: Rebuild Scope and Explain
description: >-
  A change in the environment rebuilds every document it may affect, and a user can find out why a
  document was rebuilt.
tags:
  - area: hashing
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:db72c5e66cf26451fb6422757f9130f70e843efcb4dcdd2252b2166b13fa640e
---

## Context

Which configuration key could affect which file is guesswork. A needless rebuild is cheaper than a
stale document, but a mass rebuild whose cause cannot be named is the failure the scheme exists to
prevent.

## Requirement

- A change of the provider set or of protonotary's configuration rebuilds every document it may
  affect; a needless rebuild is preferred over a stale document.
- A provider that disappeared, moved or changed origin is detected, and the documents it may affect
  are rebuilt.
- For a rebuilt document, one command names the input that moved, and for providers which one.
- A change in another tool's part of the data tree rebuilds nothing; a change in shared record data
  rebuilds exactly the documents that read it.

## Goals

- Every rebuild has a cause that one command can name.

## Stakeholders

- Maintainers reviewing unexpected document changes.
- Other tools sharing the data tree, such as field-marshall.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
