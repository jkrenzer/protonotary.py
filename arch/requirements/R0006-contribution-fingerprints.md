---
title: Code and Declarative Contributions Carry Fingerprints
id: R0006
addressed_by:
  - D0005
  - D0018
  - D0021
  - D0031
  - S0001
  - S0006
short_title: Contribution Fingerprints
description: >-
  Everything a provider or project contributes has a fingerprint that moves exactly when the
  contribution changes.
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
data_hash: c1:sha256:4ea3a0a10d01a9e52db30eae5c975fccf200aebc22defb6b3202b7144fdbb000
---

## Context

Locally supplied definitions must move digests the moment they change, while a reformatting
generator upgrade should rebuild nothing.

## Requirement

- Every provider, model and supplied root model has a fingerprint that moves when what it
  contributes changes, and only then.
- A contribution whose fingerprint cannot be trusted is reported (R0009), never silently accepted.
- A supplied root model is listed with the loaded providers.

## Goals

- A hand-written, a committed generated and a load-time generated model fingerprint alike.

## Stakeholders

- Consuming projects relying on incremental builds.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

Goals, not requirements: a hand-written, a committed generated and a load-time generated model
fingerprint alike, and an upgrade of a generator that only reformats its output rebuilds nothing. A
model's fingerprint includes the code that defines it (S0001, D0031), so both can move it.
