# Installation

This page covers installing protonotary and the version numbers it reports.

## Requirements

Protonotary requires Python 3.11 or later. It needs no git: it never calls git and runs the same in
any folder.

## Installing the package

Installation from PyPI is planned. Until then, install protonotary from a release's files or from
the repository.

From the wheel attached to a [GitHub Release](https://github.com/jkrenzer/protonotary.py/releases),
for `0.1.0a1`:

```bash
release=https://github.com/jkrenzer/protonotary.py/releases/download/v0.1.0a1
pip install "$release/protonotary-0.1.0a1-py3-none-any.whl"
```

From the repository, at a release tag; pip builds the package and needs git for this:

```bash
pip install "git+https://github.com/jkrenzer/protonotary.py.git@v0.1.0a1"
```

The MCP server for AI agents, `protonotary serve`, needs the `[mcp]` extra; its experimental code
mode needs `[mcp-code]` as well ({doc}`mcp-server`). The toolset for pydantic-ai agents needs the
`[pydantic-ai]` extra ({doc}`pydantic-ai`). Name the extra after the package, for example
`pip install "protonotary[mcp] @ git+https://github.com/jkrenzer/protonotary.py.git@<tag>"`.

To keep the `protonotary` command apart from your projects' environments, use
[pipx](https://pipx.pypa.io/) with the same argument: `pipx install <wheel URL or git+URL>`.

Check the installation:

```bash
protonotary --version
```

To work on protonotary itself, see the developer page {doc}`../developer/setup`.

## Version numbers

The package version, which pip and `protonotary --version` show, is spelt the Python way
([PEP 440](https://peps.python.org/pep-0440/)), e.g. `0.1.0a1`. Versions inside protonotary's files,
such as a record set's version, use [SemVer](https://semver.org/), e.g. `0.1.0-alpha.1`. Both name
the same release; the developer notes on {ref}`version spelling <version-spelling>` give the full
mapping.

A build from a commit between two releases has a development version such as
`0.1.0a2.dev3+g9f2c1ab`: three commits after `0.1.0a1`, at commit `9f2c1ab`.
