---
title: Name the Root Options and the Root Preference and Fix Their Precedence
id: D0062
uuid: f2004c46-5741-4d0f-8df5-450622672177
addresses:
  - R0003
short_title: Root Discovery Details
description: >-
  `--root` and `$PROTONOTARY_ROOT` name the root; the preference `root_discovery` (`data-file` by
  default, or `repository`) is set by `--root-discovery`, `$PROTONOTARY_ROOT_DISCOVERY` or the
  configuration, in that order.
tags: []
author: jkrenzer
date: '2026-12-03'
state: accepted
version: 1.1.0
revisions:
  - version: 1.0.0
    date: '2026-12-03'
    description: Initial record.
  - version: 1.1.0
    date: '2026-12-03'
    description: >-
      Root without a data file, an unknown preference beside a named root, both notes under `-v`.
data_hash: c1:sha256:339024d74dd8dfa15220910faec24de43f363e99841fb858c1df31f55889fef5
---

## Context

D0061 records the maintainer's hierarchy and leaves open the names, the precedence between option,
environment and configuration, how a named root combines with `--data`, the subfolder case, the
digest and what `doctor` reports.

## Decision

- The global option `--root <folder>` and the environment variable `$PROTONOTARY_ROOT` name the root
  directly, the option over the variable; a relative path resolves against the working directory; a
  named root wins over every preference.
- The data file is still `--data`, else `$PROTONOTARY_DATA`, else the nearest `protonotary.yaml`
  upwards; with a named root the search starts at the working directory when it lies inside the
  root, else at the root, and never goes above the root; a data file outside a named root exits 1
  (D0051).
- Without a data file and without a named root, the root is the working directory, whatever lies
  above it; `init` in an empty folder relies on this.
- The preference is the setting `root_discovery` with the values `data-file`, the default, and
  `repository`; `data-file` makes the folder holding the data file the root, whatever the file's
  name; `repository` is the rule until 0.1.0a1, the nearest folder above the data file holding
  `pyproject.toml` or `.git`, else the data file's folder.
- The preference is set by the global option `--root-discovery`, else `$PROTONOTARY_ROOT_DISCOVERY`,
  else `config/protonotary/root_discovery` in the main data file, else the default; `root_discovery`
  is a bootstrap key (D0042), read only from the main data file, and `--set` cannot reach it,
  because the root decides where includes and every other path resolve.
- Under `data-file`, a `protonotary.yaml` in a subfolder of a repository makes the subfolder the
  root and its configured paths relative to it; under `repository` the subfolder rule of S0002 holds
  unchanged. Every configured path still must resolve inside the root (D0051), so a project with
  files above its data file chooses `repository` or names the root.
- Neither the preference nor a named root enters the configuration digest (D0020): they locate the
  project rather than shape its output, and the lock's paths are relative to the root, so another
  root shows as other files.
- `doctor` reports, as a note, the root and the rule that found it: `--root`, `$PROTONOTARY_ROOT`,
  or the preference with its source (option, environment, configuration or default); under
  `data-file`, when a `pyproject.toml` or `.git` lies above the root, a second note names that
  folder and the `repository` preference. Neither is a problem. `-v` logs the same notes.
- A named root that is not an existing folder, an unknown preference value, also when a named root
  makes the preference moot, a data file outside a named root and `--set root_discovery=...` exit 1,
  configuration; a misspelt option or variable shows at once rather than when the named root is
  dropped.
- Accepted as proposed by the maintainer, 2026-12-03.

## Alternatives Considered

- Default: the nearest folder holding a `protonotary.yaml`, treated as a root marker ahead of
  `pyproject.toml` and `.git`: not chosen, because it differs from the data file's folder only when
  `--data` names a file of another name, and then it would split data and root again.
- With a named root and no `--data`, always `<root>/protonotary.yaml`: not chosen, because a project
  may keep its data file in a subfolder of the root.
- Letting `--set` reach `root_discovery`: not chosen, because `--set` applies after the root is
  known (D0042); `--root-discovery` covers the one-run case.
- Taking the preference into the configuration digest: not chosen, because the same project under
  the same root builds the same output whichever rule found the root.
- The option name `--project`: not chosen, because `root` is the term S0002 uses.

## Consequences

- S0002, S0005 and S0011 state the names, the precedence, the error cases and the `doctor` note.
- A project with configured paths above its data file's folder must set `root_discovery: repository`
  or name the root once 0.1.0a2 is out.

## References and Links

- **Decisions**:
  - [D0061: Root Discovery Hierarchy](D0061-root-discovery-hierarchy.md)
  - [D0020: Config Digest by Protonotary](D0020-config-digest-by-protonotary.md)
  - [D0042: Configuration Merge Rules](D0042-configuration-merge-rules.md)
  - [D0051: Paths Stay in Scope](D0051-paths-stay-in-scope.md)
- **Specifications**:
  - [S0002: Project Data Tree](../specifications/S0002-project-data-tree.md)
  - [S0005: Exit Codes](../specifications/S0005-exit-codes.md)
  - [S0011: Commands and Options](../specifications/S0011-commands-and-options.md)

## Notes

Recommended by the architecture recorder; the maintainer accepted all points as proposed on
2026-12-03. Implemented for 0.1.0a2. Revision 1.1.0 records the root without a data file, the
unknown preference beside a named root and both notes under `-v`, as recommended and accepted by the
maintainer on 2026-12-03.
