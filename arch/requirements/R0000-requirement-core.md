---
title: Requirement Documentation Core Document
id: R0000
uuid: 2147bc4b-7d57-43e3-ae75-a3632a76a374
short_title: Requirement Core
description: Rules for protonotary's requirement records and the index of all requirements.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:813b2e44a68f08084ca1c2d6c35ac88a77a189f818a6e7068d0529f617027deb
---

## Introduction

This document is the core and root of protonotary's requirement documentation. A requirement record,
identified as `R####`, states what protonotary must achieve and under which conditions.

The records are data in `arch/data/requirements.yaml` and are rendered by protonotary itself.

A requirement states a need and leaves the solution to decisions and specifications. In the
maintainer's words: "requirements should normally not require a specific solution lest and leave
this addressing to decisions and specifications."

## Rules

Following rules are to be applied to the files in this folder:

- Do not edit the rendered documents. Change the data in `arch/data/` and run `protonotary build`.
- One record covers one requirement; related design items may share a record.
- File names are lower-kebab-case of the record ID and short title.
- Short and long title shall be descriptive and specific.
- Use clear language and be concise but do not resort too much to short or partial sentences.

Following rules are to be applied to the content of a record:

- Make each obligation verifiable where possible.
- List the decisions and specifications that address the requirement in `addressed_by`.

## Requirements

- [R0001: Built-In Record Kinds](R0001-built-in-record-kinds.md): Protonotary ships ready-to-use
  kinds for decision, requirement and specification records, so that a project keeps validated
  architecture records without writing models or templates of its own.
  - Tags: `area: records`
- [R0002: Verbs and Agent Tools](R0002-verbs-and-agent-tools.md): Scripts, task runners and agent
  configurations keep calling protonotary's verbs and agent tools by their names and arguments from
  the installed command.
  - Tags: `area: cli`
- [R0003: Project-Relative Paths](R0003-project-relative-paths.md): Protonotary resolves paths
  against the consuming project and keeps them inside it, and nothing it publishes points into
  another repository.
  - Tags: `area: paths`
- [R0004: Project Contributions](R0004-project-contributions.md): Projects add their own record
  kinds, templates and other contributions without changing protonotary, from named, versioned
  sources that never shadow one another silently.
  - Tags: `area: extension`
- [R0005: Single Registry](R0005-single-registry.md): Every kind is resolved in exactly one place,
  and a user can see what was loaded and from where.
  - Tags: `area: extension`
- [R0006: Contribution Fingerprints](R0006-contribution-fingerprints.md): Everything a provider or
  project contributes has a fingerprint that moves exactly when the contribution changes.
  - Tags: `area: hashing`
- [R0007: Data Hash Scope](R0007-data-hash-scope.md): `data_hash` is the digest of the record's own
  canonical data, the same standalone and in the project, and never includes the schema that
  validated it.
  - Tags: `area: hashing`
- [R0008: Rebuild Scope and Explain](R0008-rebuild-scope-and-explain.md): A change in the
  environment rebuilds every document it may affect, and a user can find out why a document was
  rebuilt.
  - Tags: `area: hashing`
- [R0009: Degradations](R0009-degradations.md): An input protonotary cannot fingerprint reliably is
  made visible and can fail a strict build; an outdated lock is never an error.
  - Tags: `area: hashing`
- [R0010: Facet Namespacing](R0010-facet-namespacing.md): Protonotary and other tools can share one
  data tree: each tool's part is kept apart, and what belongs to others survives protonotary.
  - Tags: `area: data-tree`
- [R0011: Multi-File Data Tree](R0011-multi-file-data-tree.md): Data may be spread over several
  files without changing any digest, and the origin of every part stays explainable.
  - Tags: `area: data-tree`
- [R0012: Configuration Loading](R0012-configuration-loading.md): Configuration can come from more
  than one source, is validated as a whole against what the loaded providers accept, and an unknown
  key is reported with suggestions.
  - Tags: `area: config`
- [R0013: One Data Layout](R0013-one-data-layout.md): Protonotary accepts one data layout; data in
  an older layout is refused with a message showing the current shape.
  - Tags: `area: data-tree`
- [R0014: Configurable Kind Locations](R0014-configurable-kind-locations.md): Where each kind's
  documents go is configurable with defaults from its provider, and nothing but the project's record
  data is read as record data.
  - Tags: `area: paths`
- [R0015: Supplied Root Model](R0015-supplied-root-model.md): A project may validate its data tree
  with its own root model and still get protonotary's behaviour, fields and defaults.
  - Tags: `area: extension`
- [R0016: Deliberate Output Changes](R0016-deliberate-output-changes.md): Unintended changes of
  rendered output are caught before they reach a release.
  - Tags: `area: testing`
- [R0017: Generator and Hooks](R0017-generator-and-hooks.md): Projects that generate models from
  schemas get the same documented generation for every consumer, and ready-made hooks for it and for
  the check commands.
  - Tags: `area: tooling`
- [R0018: Formatter and Linter Types](R0018-formatter-and-linter-types.md): Formatting and linting
  of rendered documents follow the project's own workflow: protonotary hard-wires neither, and
  reports what the linter finds.
  - Tags: `area: formatting`
- [R0019: Public Extension Interfaces](R0019-public-extension-interfaces.md): Every extension point
  is a public, documented interface that the built-ins implement too, so that consumers extend
  protonotary without forking it.
  - Tags: `area: extension`
- [R0020: Exit Codes](R0020-exit-codes.md): A script can tell from protonotary's exit code what kind
  of result it got, the same way for every command.
  - Tags: `area: cli`
- [R0021: Canonical Digests](R0021-canonical-digests.md): Equal content hashes equal on every
  platform and from every input form, and a digest says how it was made.
  - Tags: `area: hashing`
- [R0022: Room for Prose Documents](R0022-room-for-prose-documents.md): Protonotary builds no
  reports or prose documents yet, but its rendering must allow template-to-template rendering and
  functions that walk documents.
  - Tags: `area: rendering`
- [R0023: Renderer Version in the Lock](R0023-renderer-version-in-the-lock.md): The lock tells
  exactly which protonotary produced the documents, also for unreleased builds, and the documents
  never carry it.
  - Tags: `area: hashing`
- [R0024: Versioned Records](R0024-versioned-records.md): Every record and the record set as a whole
  are versioned under a decided and specified versioning scheme and increment policy, so a reference
  to a record stays unambiguous over time.
  - Tags: `area: records`
- [R0025: Recoverable Writes](R0025-recoverable-writes.md): An interrupted or failed write never
  leaves the project in a state protonotary cannot name and undo, and a change can be looked at
  before it takes effect.
  - Tags: `area: writing`
- [R0026: Non-Record Project Data](R0026-non-record-project-data.md): A document can show project
  data that is not a record, such as a list kept in a data file, without that data becoming a record
  kind.
  - Tags: `area: rendering`
- [R0027: Stable Record Identity](R0027-stable-record-identity.md): Every record keeps one identity
  that survives changes of its ID, of its document's name and of the ID format.
  - Tags: `area: data`
