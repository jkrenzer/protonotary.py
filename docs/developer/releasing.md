# Releasing

Pushing a `v*` tag publishes the package to PyPI.

## How versions are made

Two tools share the work:

- [bump-my-version](https://callowayproject.github.io/bump-my-version/) is the normative way to
  raise the version: directly, or through the `poetry do release-*` tasks below. It writes the
  release version into `[tool.poetry] version` in `pyproject.toml` (and into any other file listed
  under `[[tool.bumpversion.files]]`), commits, and creates the annotated tag `v<version>`.
- [poetry-dynamic-versioning](https://github.com/mtkennerly/poetry-dynamic-versioning) gives every
  build its version from git, once enabled.

```{note}
Dynamic versioning is configured but not active yet: `[tool.poetry-dynamic-versioning]` in
`pyproject.toml` has `enable = false`. While a Poetry command runs, the plugin writes the build-time
version into `pyproject.toml` and restores the file when the command ends. poethepoet's Poetry
plugin ends a failing `poetry do` task, and `poetry do` without a task, with `SystemExit`, which
skips that restore: the file keeps the build-time version and `enable = false`, which also turns the
plugin off. Before enabling it, the plugin is limited to the commands that need the version,
`POETRY_DYNAMIC_VERSIONING_COMMANDS=install,sync,build,publish,version` (set in the CI workflows
and, for development, in the container image), and a pre-commit hook, `pyproject-version-restored`,
fails when `pyproject.toml` is left in the rewritten state. Until enabled, every build, wheel and
editable install reports the version in `[tool.poetry] version` (today `0.1.0`), whatever the
commit. The rest of this section describes the behaviour once enabled.
```

Tags exist only for real releases: final versions and pre-releases (`a`, `b`, `rc`). A commit
without a release tag, also on `main`, releases nothing; once dynamic versioning is enabled, its
builds are development releases whose version poetry-dynamic-versioning derives from the last
release tag. Nobody tags them.

| Commit                     | Version of the build    |
| -------------------------- | ----------------------- |
| tagged `v0.1.0a1`          | `0.1.0a1`               |
| 3 commits after `v0.1.0a1` | `0.1.0a2.dev3+g9f2c1ab` |
| tagged `v0.1.0`            | `0.1.0`                 |
| 3 commits after `v0.1.0`   | `0.1.1.dev3+g9f2c1ab`   |

After a pre-release the development version counts towards the next pre-release of the same stage;
after a final release, towards the next patch. `dev3` is the number of commits since the tag,
`g9f2c1ab` the abbreviated commit hash.

This applies to every way chancellor is built: wheels and sdists, `poetry install` in a checkout,
and installs straight from the repository URL (`pip install git+https://…`). Archive downloads,
which carry no git history, take the version from `.git_archival.json`, which `git archive` fills
in. `chancellor.__version__` and `chancellor --version` read the installed package metadata.

An editable install (`poetry install`) records the version at install time; it does not change with
later commits until the next `poetry install`. Poetry installs the plugin into `.poetry/` in the
repository on the first `poetry install`, which therefore still records the version from
`pyproject.toml`; run it a second time to get the version from git.

(version-spelling)=

## Version spelling: PEP 440 and SemVer

The Python package uses [PEP 440](https://peps.python.org/pep-0440/) versions, because pip, PyPI and
every other Python packaging tool parse, order and compare versions by PEP 440 only. Chancellor's
own files, such as the record set in `arch/`, use [SemVer](https://semver.org/). The two spellings
map one to one:

| Package (PEP 440) | SemVer          |
| ----------------- | --------------- |
| `0.1.0a1`         | `0.1.0-alpha.1` |
| `0.1.0b2`         | `0.1.0-beta.2`  |
| `0.1.0rc1`        | `0.1.0-rc.1`    |
| `0.1.0`           | `0.1.0`         |

Tags use the package spelling: `v0.1.0a1`, not `v0.1.0-alpha.1`. Development releases have no SemVer
counterpart in this mapping: they are not releases.

## Procedure

1. Make sure `main` is green and checked out locally.

2. Bump the version. Each task updates `pyproject.toml`, commits the change as
   `chore(release): bump version …` through the pre-commit hooks, and creates the tag `v<version>`:

   | Task                                | Example                                             |
   | ----------------------------------- | --------------------------------------------------- |
   | `poetry do release-pre`             | `0.1.0a1` → `0.1.0a2` (refuses a final version)     |
   | `poetry do release-stage`           | `0.1.0a2` → `0.1.0b1` → `0.1.0rc1` → `0.1.0`        |
   | `poetry do release-patch`           | `0.1.0` → `0.1.1`                                   |
   | `poetry do release-minor`           | `0.1.0` → `0.2.0`                                   |
   | `poetry do release-major`           | `0.1.0` → `1.0.0`                                   |
   | `poetry do release-version 0.2.0a1` | any version, e.g. the first pre-release of a series |

   A major, minor or patch bump always gives a final version, also from a pre-release (`0.1.0rc1` →
   `0.1.1` skips `0.1.0`): finish a series with `release-stage`. To start a pre-release series, name
   its first version with `release-version`. To see what each bump would give, run
   `poetry run bump-my-version show-bump`.

3. Push the commit and the tag:

   ```bash
   git push origin main
   git push origin v<version>
   ```

4. The `release` workflow runs the full test matrix and checks that the tag equals the version
   bump-my-version wrote. Only then does it build the package and publish it to PyPI through Trusted
   Publishing. A tag pushed without `poetry do release-*`, or on a commit whose tests fail,
   publishes nothing.

## TestPyPI

Running the `release` workflow manually (workflow dispatch) builds the package from the selected
branch and publishes it to TestPyPI instead. This is a dry run of the build and of Trusted
Publishing. Once dynamic versioning is enabled, package indexes reject the `+g<hash>` part, so the
job publishes the version without it, e.g. `0.1.1.dev3`. While it is off, the job publishes the
version in `pyproject.toml`. TestPyPI rejects a version that was already uploaded, so a second
dispatch from the same commit fails.

TestPyPI is a separate service with its own project names. A successful upload there says nothing
about whether the name is available on PyPI.

## First release

No release tag exists yet. While dynamic versioning is off, builds report `0.1.0` from
`pyproject.toml`, which was never released; once enabled, they report `0.0.1.dev<n>+g<hash>`. The
first release is the pre-release `0.1.0a1`, named explicitly:

```bash
poetry do release-version 0.1.0a1
```

From then on, use the other `poetry do release-*` tasks.

## One-time setup

Trusted Publishing must be configured before the first upload to each index. For a project that does
not exist there yet, this is a *pending publisher*:

- on PyPI, for the project `chancellor`, the `release.yml` workflow of this repository and the
  `pypi` environment;
- on TestPyPI, for the same project and workflow and the `testpypi` environment.

Registering the pending publisher on PyPI also shows early whether the project name is available.
