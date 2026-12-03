---
title: Every Existing Verb and Agent Tool Stays Available From the Installed Command
id: R0002
uuid: 9ca13215-35f8-4635-97e5-0aaa88393cc1
addressed_by:
  - D0026
  - D0039
  - D0040
  - D0047
  - D0048
  - S0011
  - D0049
  - D0050
  - D0054
  - D0055
  - D0056
  - S0013
  - S0014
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
data_hash: c1:sha256:f758c34a489fc02309aa05a110c8d1f0912530ed589da7206c4f01ef40c9c2bd
---

## Context

Scripts, task runners and agent configurations call protonotary's verbs and its nine agent tools by
name, so those names are a contract.

## Requirement

- Every verb and agent tool that scripts, task runners and agent configurations call stays available
  from the installed command, under its name and with its arguments; the set to keep is the verbs of
  S0011, the agent tools of S0013 and the kind names and aliases of S0007 as of 0.1.0; new verbs,
  tools and exit codes are additions.
- The kind names and aliases of S0007 as of 0.1.0 stay usable.
- An agent can render a record of any registered kind, provider kinds included, through one tool.
- The user decides which agent tools an agent gets.
- The user decides whether an agent sees every tool at once or discovers tools on demand.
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

The structured mode and `serve` with its MCP tools are implemented for 0.1.0a2 (S0013, S0014); the
pydantic-ai toolset is specified for 0.1.0a2 and not built yet. Commands and options are specified
in S0011 (D0039, D0040); `hash` and `schema` take the arguments recorded in D0026. The requirement
on discovering tools on demand was set by the maintainer on 2026-12-02.
