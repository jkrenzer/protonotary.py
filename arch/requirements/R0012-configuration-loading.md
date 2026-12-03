---
title: Configuration Comes From Several Sources and Is Validated as a Whole
id: R0012
uuid: f6bd5a29-dd6a-4b8c-a0c9-68dfba22a270
addressed_by:
  - D0004
  - D0020
  - D0034
  - D0042
  - S0002
short_title: Configuration Loading
description: >-
  Configuration can come from more than one source, is validated as a whole against what the loaded
  providers accept, and an unknown key is reported with suggestions.
tags:
  - area: config
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:cfe0b93de47159eb40531817db9f606fd7de3232345de5c24a8e69b76350f466
---

## Context

Configuration may later come from a standalone file or `[tool.protonotary]`. Its schema depends on
the providers, but the provider list cannot depend on a provider.

## Requirement

- New sources of configuration can be added without changing how configuration is loaded.
- The order of configuration sources is defined once (D0030).
- The settings that decide which providers load are read before, and independently of, the settings
  those providers define.
- All of protonotary's configuration is validated against one schema for the resolved provider set,
  and a user can print that schema.
- An unknown key is an error naming the loaded providers and the nearest valid keys.

## Goals

- New configuration sources are added without changing the loading code.

## Stakeholders

- Consuming projects choosing where their configuration lives.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
