---
title: Every Command Returns Exit Codes From One Fixed Table
id: R0020
uuid: e76b5760-4bfb-467c-bab7-20e3fcb6e1d7
addressed_by:
  - D0010
  - D0029
  - S0005
short_title: Exit Codes
description: >-
  A script can tell from protonotary's exit code what kind of result it got, the same way for every
  command.
tags:
  - area: cli
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:707a0a855299d968794a2a3c73b3b4e96845ac642914757087d4fff33ea23dc8
---

## Context

A tool that returns the same code for every failure leaves hooks and check modes unable to react
correctly.

## Requirement

- Every command returns only codes from one fixed table, each code with one meaning across all
  commands.
- The codes are documented in the command-line help, and each command names the codes it can return.
- Each code is covered by tests.

## Goals

- CI distinguishes configuration errors, invalid input, drift, degradations and lint findings.

## Stakeholders

- Scripts, hooks and CI calling protonotary.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

None.
