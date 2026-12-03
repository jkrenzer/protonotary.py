---
title: Every Kind's Location Is Configurable With Provider Defaults
id: R0014
uuid: 0e1e26af-2e3e-437c-8fb7-edd5dd8846c8
addressed_by:
  - D0019
  - D0035
  - S0002
short_title: Configurable Kind Locations
description: >-
  Where each kind's documents go is configurable with defaults from its provider, and nothing but
  the project's record data is read as record data.
tags:
  - area: paths
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:d1176df72cef6d91580b0a255c401b294c006502b8778e1672b8ff958e845a2e
---

## Context

Projects lay out their documents differently; this repository uses `arch/specifications` where the
built-in default is singular. Output-path injectivity and orphan detection rest on one folder per
kind.

## Requirement

- The location of every kind is configurable, and an omitted setting falls back to the default of
  the kind's provider.
- Files a provider ships are never read as record data; duplicate IDs and references are checked
  over the project's data only.

## Goals

- An empty configuration reproduces the built-in layout.

## Stakeholders

- Consuming projects with their own folder conventions.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

Record data is read from per-kind data files or the data tree; the folder is where documents go
(D0019).
