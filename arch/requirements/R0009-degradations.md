---
title: Unreliable Fingerprints Are Recorded as Degradations
id: R0009
addressed_by:
  - D0017
  - D0021
  - D0031
  - S0006
short_title: Degradations
description: >-
  An input protonotary cannot fingerprint reliably is made visible and can fail a strict build; an
  outdated lock is never an error.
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
data_hash: c1:sha256:0979be2818ecf84651b68b849727500db0415f6eb09e1240a45c13cdc8cb7370
---

## Context

Code that can change without its version changing, such as a loose module or a provider without a
version, makes a build irreproducible unless protonotary hashes it completely.

## Requirement

- A build input protonotary cannot fingerprint reliably is recorded for that build and reported.
- A strict build fails on such inputs; an input that could be hashed completely only informs.
- A lock written by an older or incompatible protonotary leads to a full rebuild, never to an error.

## Goals

- CI from a built wheel can prove a build reproducible with `--strict`.

## Stakeholders

- CI pipelines of consuming projects.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
