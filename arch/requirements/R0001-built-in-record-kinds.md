---
title: Protonotary Ships Ready-to-Use Kinds for Decision, Requirement and Specification Records
id: R0001
uuid: 444c6692-b621-4323-b83b-af6f424e68c5
addressed_by:
  - D0001
  - D0013
  - D0016
  - S0007
short_title: Built-In Record Kinds
description: >-
  Protonotary ships ready-to-use kinds for decision, requirement and specification records, so that
  a project keeps validated architecture records without writing models or templates of its own.
tags:
  - area: records
author: jkrenzer
date: '2026-10-30'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-30'
    description: Initial record.
data_hash: c1:sha256:9d6021c29b8805cc6567697c827b0099c6e44d93f98bd11cbc5ef61d4e2db074
---

## Context

Architecture records are useful when they look the same across a project and can be checked by
tools. Protonotary's first purpose is to keep decision, requirement and specification records as
validated data and render them into Markdown documents, without a project writing models or
templates of its own.

## Requirement

- Protonotary ships kinds for decision, requirement and specification records, each with a core
  document that introduces the kind, states its rules and indexes its records.
- A project with an empty configuration can validate and render records of all three kinds.
- Invalid record data is refused: missing required values, blank text, wrong types, unknown field
  names and malformed nested entries; every violation is reported in one run.
- An optional value that is omitted, null or blank means "not given", and validation never changes
  the input.
- A record's revision history is ordered and free of duplicates, and its last revision gives the
  record's version.
- Authors and AI agents can learn what every field means from the schema alone.
- Rendered documents wrap at the configured line width, keep their Markdown structure and
  indivisible content whole, and pass a Markdown linter at the default width.
- A record rendered on its own can be matched to the data it came from.
- Guidance the kinds give authors is self-contained and points into no other repository.
- Revision versions follow the project's configured versioning scheme (R0024).

## Goals

- A project documents its architecture with protonotary from an empty configuration.
- Authors and AI agents learn the accepted inputs from the schema alone.

## Stakeholders

- Projects that document their architecture as records.
- Authors and AI agents writing records, who rely on clear validation messages.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
