---
title: Fingerprint Code by Where It Comes From, Along One Path
id: D0031
uuid: 503f8c6f-17f5-4511-abf9-f2637e27a92d
addresses:
  - R0006
  - R0009
short_title: One Code Fingerprint Path
description: >-
  Every piece of Python code protonotary loads is fingerprinted by one function, by its distribution
  version, its source digest or its static import closure.
tags: []
author: jkrenzer
date: '2026-10-29'
state: accepted
version: 1.0.0
revisions:
  - version: 1.0.0
    date: '2026-10-29'
    description: Initial record.
data_hash: c1:sha256:ddb8796b3427ebab6a27d205eeb2c0224303ddf56b6bc9ad0750a42fe6fe9bdd
---

## Context

Models, providers, overrides, loaders and root models arrive as installed distributions, editable
installs, files in the project or helper modules those files import. Fingerprinting only some of
them lets code change output unnoticed.

## Decision

- A module of an installed distribution is fingerprinted by the distribution's version string; a
  development version (`.devN`, local `+g<hash>`) of a non-editable installed distribution, such as
  a development wheel, keeps its full version, because nothing else identifies its code.
- In an editable install, the fingerprint is the version, reduced to the release it leads to, plus a
  source digest of the top-level package; the build records an `editable-install` degradation only
  when that source digest is incomplete (D0017).
- Any other module is fingerprinted by the digest of its own source and every module it imports,
  found statically without executing anything; the walk stops at the standard library, at installed
  distributions and at protonotary itself.
- An import that cannot be resolved, or whose name is computed, records an `unfingerprinted-code`
  degradation; an optional import guarded by `except ImportError` that does not resolve is recorded
  as absent.
- Where a source digest sits next to a version, the recorded version is the version stripped of its
  `.devN` and local `+<label>` parts, which is the release the build leads to
  (`0.1.0a3.dev2+g1a2b3c` is recorded as `0.1.0a3`), not the last tagged release, because a wheel
  cannot see tags. This applies to the lock's `renderer`, to editable installs, to code providers
  including third-party plugins and to distributions in code closures. Changes between releases are
  covered by the source digest, so the lock stays stable across development commits (D0015).

## Alternatives Considered

- No alternative evaluation was documented for this decision.

## Consequences

- The Python patch version and files a module reads at runtime stay outside every digest; the Python
  implementation and its major.minor version are in the `api` part (D0017).
- Model overrides in both forms and their helper modules are fingerprinted (D0025).
- The user documentation explains how protonotary fingerprints code.
- For a non-editable development wheel, the `api` digest uses the full development version, while
  the lock's `renderer` field records the release part only; `renderer` is informational and does
  not enter the digest. The maintainer confirmed this on 2026-11-27.

## References and Links

None.

## Notes

None.
