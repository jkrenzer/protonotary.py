---
title: An Item Keeps Its Identity When Document Names or the ID Format Change
id: R0027
uuid: 2c1bf652-df52-45ed-8778-8c8efaa24171
addressed_by:
  - D0057
  - D0058
  - S0006
  - S0007
  - D0060
  - S0004
short_title: Stable Record Identity
description: >-
  Every record keeps one identity that survives changes of its ID, of its document's name and of the
  ID format.
tags:
  - area: data
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
data_hash: c1:sha256:3aa8cd53b4823ba3c16b252a6615eec8d75797acb8eb024207926ad80f2bcd0c
---

## Context

A record is known by its ID and by its document's file name. Both can change: a short title is
reworded, records are renumbered, or a project changes its ID format. Whatever refers to the record
from outside then loses track of it.

## Requirement

- Even if document naming or the ID format changes, the identity of a record is preserved
  (maintainer, 2026-12-03).
- A change of an item's identity is detected and reported, never accepted silently.

## Goals

- A record whose ID, short title or ID format changes can still be recognised as the same record.

## Stakeholders

- Consuming projects that renumber records or change their ID format.
- Tools and agents that track records across such changes.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

Addressed for 0.1.0a2 by D0057, D0058 and D0060, all implemented.
