---
title: The Data Tree May Span Several Files Without Changing Any Digest
id: R0011
addressed_by:
  - D0019
  - D0020
  - S0002
short_title: Multi-File Data Tree
description: >-
  Data may be spread over several files without changing any digest, and the origin of every part
  stays explainable.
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
data_hash: c1:sha256:727c5f2fd2b9f456b1012360bcf09c736bbc518b0315fd6f6fe31a654d511e79
---

## Context

A single file suits small projects; larger ones split by kind or topic. File layout is not content.

## Requirement

- Data can be split over several files by one documented rule.
- A conflicting definition across files is an error naming every site involved.
- Splitting a file into several, or merging them back, changes no digest; a test covers it.
- The origin of every section and record can be explained.

## Goals

- Reorganizing the data files never causes a rebuild.

## Stakeholders

- Authors organizing large record sets.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
