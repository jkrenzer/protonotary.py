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
data_hash: c1:sha256:8ee4aee05ce68c77c7a9ec4b965078e3c701d8441dacf148d2981a2e144c34e8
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

The CI version-bump check is not built yet; the maintainer moved it from 0.1.0a2 to 0.1.0a3 on
2026-12-02 (D0022).
