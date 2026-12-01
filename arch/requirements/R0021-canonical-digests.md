---
title: Every Digest Is Made From One Specified Canonical Form
id: R0021
addressed_by:
  - D0006
  - D0011
  - D0020
  - S0003
  - S0004
short_title: Canonical Digests
description: >-
  Equal content hashes equal on every platform and from every input form, and a digest says how it
  was made.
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
data_hash: c1:sha256:c3290bc65bc5aca1a002a11e20bb37ce2af2844cf11bcb09470f2659e67cd8bd
---

## Context

Hand-rolled canonicalizers break at key sorting and number formatting, and a CRLF checkout must not
move a digest.

## Requirement

- Data that means the same hashes the same, whatever its input form, its defaults written or
  omitted, its file layout or the platform.
- Which fields stay out of a digest is declared where the data is defined, not decided by each
  caller.
- A digest says which canonical form produced it, and a digest of an unknown form leads to a
  rebuild, never to a comparison.

## Goals

- Equal content hashes equal on every platform and from every input form.

## Stakeholders

- Every consumer relying on incremental builds and reviewable hashes.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
