---
title: Every Existing Verb and Agent Tool Stays Available From the Installed Command
id: R0002
addressed_by:
  - D0026
  - D0039
  - D0040
  - D0047
  - D0048
  - S0011
  - D0049
  - D0050
short_title: Verbs and Agent Tools
description: >-
  Scripts, task runners and agent configurations keep calling protonotary's verbs and agent tools by
  their names and arguments from the installed command.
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
data_hash: c1:sha256:78ad115ed63900d20b3e92ca450ba57234ad9661eb38bb40ce52cd60b2a2cf7d
---

## Context

Scripts, task runners and agent configurations call protonotary's verbs and its nine agent tools by
name, so those names are a contract.

## Requirement

- Every verb and agent tool that scripts, task runners and agent configurations call stays available
  from the installed command, under its name and with its arguments; the set to keep is the verbs
  and tools of S0011 and the kind names and aliases of S0007 as of 0.1.0; new verbs, tools and exit
  codes are additions.
- The kind names and aliases of S0007 as of 0.1.0 stay usable.
- An agent can render a record of any registered kind, provider kinds included, through one tool.
- The user decides which agent tools an agent gets.
- A user who does not use an agent framework does not need it installed.

## Goals

- A project calls protonotary through its installed command, from scripts, task runners and
  `.mcp.json`.

## Stakeholders

- Authors and AI agents writing records through the CLI or MCP tools.

## Responsibility

- Jörn Krenzer (jkrenzer), protonotary maintainer.

## References and Links

None.

## Notes

`serve` and the MCP tools are not built yet; they are planned for 0.1.0a2, on fastmcp (D0011).
Commands and options are specified in S0011 (D0039, D0040); `hash` and `schema` take the arguments
recorded in D0026.
