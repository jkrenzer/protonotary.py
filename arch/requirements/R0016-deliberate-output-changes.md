---
title: Rendered Output Changes Only Deliberately Between Versions
id: R0016
addressed_by:
  - D0022
short_title: Deliberate Output Changes
description: Unintended changes of rendered output are caught before they reach a release.
tags:
  - area: testing
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:5323ec458b69983ea4130a52eddfd1d314429ddd051f509f0e557e142b0c9eaa
---

## Context

Consuming projects rely on the version to know when their documents may change. A change to
templates or rendering that alters output without a version bump breaks that silently.

## Requirement

- Sample records covering every built-in kind and template are rendered and compared byte for byte
  with committed renders.
- The committed renders change only deliberately, by a documented step.
- A pull request that changes rendered output without a version increase fails.
- Rendered documents do not depend on the renderer's version or on whether git is available.

## Goals

- No unintended output change reaches a release.

## Stakeholders

- Consuming projects upgrading protonotary.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

The CI version-bump check is not built yet; it is slotted for 0.1.0a2 (D0022).
