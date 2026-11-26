---
title: Documents Can Draw on Project Data That Is Not a Record
id: R0026
addressed_by:
  - D0043
short_title: Non-Record Project Data
description: >-
  A document can show project data that is not a record, such as a list kept in a data file, without
  that data becoming a record kind.
tags:
  - area: rendering
author: jkrenzer
date: '2026-11-26'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-11-26'
    description: Initial record.
data_hash: c1:sha256:ee56f53c73fa2ec4241b949e961add0c50e30d291c1e5367915948b7fc78d507
---

## Context

Some documents need data that is not a record, such as the list of a project's branches. Declaring a
record kind for every such list would turn plain data into records with IDs, states and revisions.

## Requirement

- A document can show data from the project that is not a record.
- Such data needs no record kind, ID or revision history.
- Such data can be validated before a document uses it.
- A change of such data rebuilds the documents that use it, and only those.

## Goals

- A specification can list a project's branches from one data file.

## Stakeholders

- Consuming projects whose documents show lists and tables of project data.

## Responsibility

- Jörn Krenzer (jkrenzer), chancellor maintainer.

## References and Links

None.

## Notes

None.
