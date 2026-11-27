---
title: Writes Are Recoverable and Can Be Reviewed Before They Land
id: R0025
addressed_by:
  - D0023
  - D0046
  - D0047
  - S0012
  - D0051
short_title: Recoverable Writes
description: >-
  An interrupted or failed write never leaves the project in a state chancellor cannot name and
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
data_hash: c1:sha256:b27e45ec9a2e3e2bd38d84acabd003ac831487abeb7015409891d1716a2f6ba8
---

## Context

Chancellor writes documents, its lock and later record data into a project that people and agents
edit as well. A crash, a full disk or a second writer must not leave a half-written project behind,
and an agent's change should be visible before it takes effect.

## Requirement

- After an interrupted or failed write, either every change of that write has landed, or the project
  can be returned to its state before the write.
- Chancellor detects an interrupted write and tells the user how to settle it.
- A file chancellor overwrites or deletes can still be restored for a while after the write.
- A change can be prepared without touching the project, inspected, and then applied or discarded.
- Two writers never interleave their changes to one project.
- A write never overwrites a file that changed after the change was prepared.

## Goals

- Nobody needs git or hand work to repair a project after a failed write.

## Stakeholders

- Users running chancellor.
- Agents changing records through MCP.
- CI jobs that build documents.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

None.
