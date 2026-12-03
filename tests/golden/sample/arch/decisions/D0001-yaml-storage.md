---
title: Store the Sample Data as YAML
id: D0001
uuid: 31b26c5d-34bb-4e29-ad62-76c830758abb
addresses:
  - R0001
short_title: YAML Storage
description: The sample data is kept in YAML files under version control.
tags:
  - storage
  - area: data
author: sample-team
date: '2026-10-02'
state: accepted
version: 1.1.0
revisions:
  - version: 1.0.0
    date: '2026-10-02'
    description: Initial record.
  - version: 1.1.0
    date: '2026-10-05'
    description: Clarify the alternatives.
data_hash: c1:sha256:507026f7398bf8cef98ed5aebe6fe4b1472697f83e9ad79ae67409c11b104a35
---

## Context

The sample project needs a storage format that people can review in pull requests and that tools can
validate before anything is rendered. Binary formats and databases make review hard.

## Decision

- Keep all sample data in YAML files.
- Validate every file against the models before rendering.
  - Invalid files fail the build.

## Alternatives Considered

- JSON is equally strict but harder to comment, so it was rejected.

## Consequences

- Reviews show data changes line by line.
- Authors have to quote version strings.

## References and Links

- **Addressed requirements**: The requirement this decision answers.
  - [R0001: Reviewable Data](../requirements/R0001-reviewable-data.md)
- **YAML specification**.

## Notes

None.
