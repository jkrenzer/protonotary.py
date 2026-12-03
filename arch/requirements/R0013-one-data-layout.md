---
title: Data Has One Layout, and Older Layouts Are Refused
id: R0013
uuid: f2dc8b78-c6c6-41e7-b059-59852f99aa87
addressed_by:
  - D0012
  - S0002
short_title: One Data Layout
description: >-
  Protonotary accepts one data layout; data in an older layout is refused with a message showing the
  current shape.
tags:
  - area: data-tree
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:e6eee3d4ab5e44efeda3427f4fdb9da56a0b32e512ff5228a940084f99049beb
---

## Context

No released data uses the unscoped layout, so a shim would carry cost and no benefit.

## Requirement

- The data tree declares what kind of data tree it is.
- Data in an older layout fails to load with a message showing the current shape.
- Older layouts get no compatibility path.

## Goals

- One layout to document, validate and test.

## Stakeholders

- Projects with data in the unscoped layout, which rewrite it once.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
