---
title: Writes Are Recoverable and Can Be Reviewed Before They Land
id: R0025
uuid: 507c87e1-d4b4-4db3-a8d2-2638c7e1bfea
addressed_by:
  - D0023
  - D0046
  - D0047
  - S0012
  - D0051
  - D0052
short_title: Recoverable Writes
description: >-
  An interrupted or failed write never leaves the project in a state protonotary cannot name and
  undo, and a change can be looked at before it takes effect.
tags:
  - area: writing
author: jkrenzer
date: '2026-11-25'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-25'
    description: Initial record.
data_hash: c1:sha256:07ccc76d99f181e5117d68cd28b0b09835ddc5250b13059d0fe59c26e6ae8da2
---

## Context

Protonotary writes documents, its lock and later record data into a project that people and agents
edit as well. A crash, a full disk or a second writer must not leave a half-written project behind,
and an agent's change should be visible before it takes effect.

## Requirement

- After an interrupted or failed write, either every change of that write has landed, or the project
  can be returned to its state before the write.
- Protonotary detects an interrupted write and tells the user how to settle it.
- A file protonotary overwrites or deletes can still be restored for a while after the write.
- A change can be prepared without touching the project, inspected, and then applied or discarded.
- Two writers never interleave their changes to one project.
- A write never overwrites a file that changed after the change was prepared.

## Goals

- Nobody needs git or hand work to repair a project after a failed write.

## Stakeholders

- Users running protonotary.
- Agents changing records through MCP.
- CI jobs that build documents.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
