---
title: Consumers Extend Every Step Through Public, Documented Interfaces
id: R0019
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
  consumers extend chancellor without forking it.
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
data_hash: c1:sha256:dd677eadf89f6209810223e120bc75a9bf15a65433a22b7d8c3e72092d4dc029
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

- Consumers extend chancellor without forking it.

## Stakeholders

- Plugin and provider authors.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

The `chancellor.api` reference documentation is not complete yet.
