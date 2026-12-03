---
title: Ship No Markdown Import
id: D0016
uuid: 9b0f3375-5fb0-4763-9e7d-45f50dffe647
addresses:
  - R0001
short_title: No Markdown Import
description: >-
  Protonotary ships no command that parses records back from Markdown; a project that needs one
  subclasses the model's load hook.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:e758ffdcc4682699f26753486fc5d420430b8ef93289ff54d34d676ed6ed0544
---

## Context

Records written before a project adopts protonotary often exist only as Markdown. Moving them into
data could be automated by parsing them back.

## Decision

- No built-in Markdown import.
- The API documentation shows a custom load hook as the worked example of a custom loader.
- A project moving to protonotary writes its data and reviews the re-rendered documents.

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- Paths and documents are never parsed back into records.

## References and Links

None.

## Notes

None.
