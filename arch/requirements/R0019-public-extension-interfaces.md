---
title: Consumers Extend Every Step Through Public, Documented Interfaces
id: R0019
uuid: 8bc60b2d-c66e-4559-9da1-4ec94e184cc6
addressed_by:
  - D0001
  - D0009
  - D0024
  - D0025
  - D0032
  - S0004
short_title: Public Extension Interfaces
description: >-
  Every extension point is a public, documented interface that the built-ins implement too, so that
  consumers extend protonotary without forking it.
tags:
  - area: extension
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:887e172ca5c177a9a155bda2a6fe4ad8e3c652253c809b982c87415e26b7a650
---

## Context

Configuration covers the common cases. Everything past them is a class the consumer writes, which is
cheaper to support than an option for every edge case.

## Requirement

- Every extension point is a public interface, and the built-in types implement the same interfaces
  on no privileged path.
- A consumer can supply its own implementation of any extension point, named in configuration.
- A consumer changes one step of a built-in behaviour without reimplementing the rest.
- The public interfaces are documented: every class with its contract, its hooks and a minimal
  working example.
- A record model can change each step of a record's handling: loading, validation, canonicalization,
  indexing, serialization and saving.

## Goals

- Consumers extend protonotary without forking it.

## Stakeholders

- Plugin and provider authors.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

The `protonotary.api` reference documentation is not complete yet.
