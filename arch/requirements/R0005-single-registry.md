---
title: One Registry Resolves Every Kind and Reports What Was Loaded
id: R0005
uuid: 69242d82-e3d7-433e-899d-e39fcec4dfcb
addressed_by:
  - D0002
  - S0001
short_title: Single Registry
description: >-
  Every kind is resolved in exactly one place, and a user can see what was loaded and from where.
tags:
  - area: extension
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:4fd9c4de974e7b8326b2b003cb1a841397c2271633d03d4dd6bb2521e1f6b0ba
---

## Context

When several places resolve kinds, folders and paths, they drift apart, and a wrong resolution is
invisible unless it can be listed.

## Requirement

- A kind resolves to its provider, model, templates, defaults and folders in exactly one place.
- A user can list every loaded provider with its name, origin, fingerprint and contributed kinds.
- A provider declared in configuration but missing on disk is reported.

## Goals

- A wrong provider resolution is visible from one command.

## Stakeholders

- Maintainers debugging a project's provider set.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
