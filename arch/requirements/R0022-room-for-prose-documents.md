---
title: The First Release Leaves Room for Reports and Prose Documents
id: R0022
uuid: 080fdd42-3842-42c1-bf00-0af2a81b5075
addressed_by:
  - D0014
  - D0044
  - D0045
short_title: Room for Prose Documents
description: >-
  Protonotary builds no reports or prose documents yet, but its rendering must allow
  template-to-template rendering and functions that walk documents.
tags:
  - area: rendering
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:752a235906a68c3ca3f2cca06ef7c75b60522f22c6a73c65ec4de206b98f700d
---

## Context

Records come first. Reports and ordinary documents follow later, mostly prose written as Markdown
with Jinja2.

## Requirement

- Rendering can emit a document that still contains Jinja2 in its header, to be rendered again.
- The template environment stays open to functions that resolve include files, walk chapters and
  sections recursively and read their front matter.

## Goals

- Adding prose documents later needs no redesign of rendering.

## Stakeholders

- Future users of protonotary for reports and document templates.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
