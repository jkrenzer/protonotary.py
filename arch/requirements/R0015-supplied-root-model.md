---
title: A Consumer May Supply Its Own Root Model
id: R0015
uuid: b33c6828-ea3c-4024-b082-f59421087456
addressed_by:
  - D0030
  - D0042
  - S0002
  - S0004
short_title: Supplied Root Model
description: >-
  A project may validate its data tree with its own root model and still get protonotary's
  behaviour, fields and defaults.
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
data_hash: c1:sha256:9b1edd2ee715a68d049b6cf140b46b3732412b9c2517bc1c7bba45a51a7ae122
---

## Context

Some projects already have a data model for their records and should not have to duplicate it in
provider declarations.

## Requirement

- A project can validate its data with a root model of its own.
- The contract such a model meets is public and documented.
- Protonotary still canonicalizes, hashes, extracts references and renders for such a model.
- A supplied root model gets every protonotary field and default, configuration included, without
  restating them, and output folders stay configurable alongside it.

## Goals

- A supplied root model renders a fixture to the same bytes as the generated model.

## Stakeholders

- Projects with an existing data model.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
