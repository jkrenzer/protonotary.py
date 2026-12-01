---
title: Projects Add Kinds and Templates Without Changing Protonotary
id: R0004
addressed_by:
  - D0002
  - D0005
  - D0013
  - D0025
  - D0032
  - S0001
  - S0004
short_title: Project Contributions
description: >-
  Projects add their own record kinds, templates and other contributions without changing
  protonotary, from named, versioned sources that never shadow one another silently.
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
data_hash: c1:sha256:d7da51cac05a2948506cce7879a011eb4beb7c747d38da1d905b48dec8c76378
---

## Context

Projects need their own record kinds and templates without forking protonotary, and nothing may
shadow anything silently. The `PrefixLoader` decision taken for templates is extended to models.

## Requirement

- A project adds record kinds, templates and other contributions without changing protonotary's
  code, from its own folders or from installed packages.
- Every contribution is addressed by the name of the source that contributes it, and that source
  carries a version.
- A kind's model can be written by hand in Python or generated from a JSON Schema.
- References between records are declared on the model, so the schema the model emits shows them.
- What a contribution can extend is a fixed set listed in one place; an unknown kind of contribution
  is an error naming what is loaded.
- Contributions load in a fixed, reported order; a later one may add a kind or template but never
  silently redefine one, and an intended override is written out in configuration.
- Protonotary's built-in contributions arrive the same way as a project's own.

## Goals

- A local provider adds a record kind and renders it without a line of protonotary changing.

## Stakeholders

- Consuming projects with their own record kinds or templates.
- Plugin authors, such as a future ECSS flavour.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

A rule that a provider manifest holds binding keys only is not part of this requirement: it
contradicts the declarative `fields` of S0001, and the maintainer confirmed dropping it.
