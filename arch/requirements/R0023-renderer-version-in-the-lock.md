---
title: The Lock Records the Exact Renderer Version
id: R0023
addressed_by:
  - D0017
  - S0006
short_title: Renderer Version in the Lock
description: >-
  The lock tells exactly which protonotary produced the documents, also for unreleased builds, and
  the documents never carry it.
tags:
  - area: hashing
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:40952fb63c8acb00bec10545de2a535235675c535ecd32095a6c1c353587c883
---

## Context

poetry-dynamic-versioning gives every build a PEP 440 version, such as `0.1.1.dev3+g9f2c1ab` between
releases. A lock should trace back to the renderer source.

## Requirement

- The lock records the exact version of protonotary that wrote it, including what identifies an
  unreleased build.
- That version appears only in the lock and other metadata, never in a rendered document.
- An installation whose version may be stale is handled by a documented rule.

## Goals

- A lock can be traced to the exact renderer source that wrote it.

## Stakeholders

- Maintainers auditing generated documents.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
