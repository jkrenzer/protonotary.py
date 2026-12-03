---
title: Decision Documentation Core Document
id: D0000
uuid: b4a49906-b39f-47ed-a68d-b5af81c5877c
short_title: Decision Core
description: Rules for the decision records of the sample project and their index.
tags: []
author: sample-team
date: '2026-10-01'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-01'
    description: Initial record.
data_hash: c1:sha256:66d1ea025640f464c1a21c3551fb0e576d3ccee79fb5ba62f2596acd87c9aea5
---

## Introduction

This document is the root of the decision documentation of the sample project.

## Rules

Following rules are to be applied to the files in this folder:

- One file covers one decision.
- A changed decision gets a new revision entry.

## Decisions

- [D0001: YAML Storage](D0001-yaml-storage.md): The sample data is kept in YAML files under version
  control.
  - Tags: `storage`, `area: data`
- [D0002: Render Documents Without Network Access](D0002-render-documents-without-network-access.md):
  Rendering works offline, from local data and templates only, so that a CI runner without network
  access produces the same documents as a developer's machine does.
