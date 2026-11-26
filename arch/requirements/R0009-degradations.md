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
  An input chancellor cannot fingerprint reliably is made visible and can fail a strict build; an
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
data_hash: c1:sha256:7121569f111751c513827cf17d9d1d6d89ea04fef7bbef8a43e0878537c49437
---

## Context

Code that can change without its version changing, such as a loose module or a provider without a
version, makes a build irreproducible unless chancellor hashes it completely.

## Requirement

- A build input chancellor cannot fingerprint reliably is recorded for that build and reported.
- A strict build fails on such inputs; an input that could be hashed completely only informs.
- A lock written by an older or incompatible chancellor leads to a full rebuild, never to an error.

## Goals

- CI from a built wheel can prove a build reproducible with `--strict`.

## Stakeholders

- CI pipelines of consuming projects.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

None.
