# Releasing

A release is a `v*` tag on `main`, made with `cz bump`. Pushing it makes the `release` workflow test
and build the package, create the GitHub Release with the changelog section and the built files, and
publish the package to PyPI once publishing is enabled.

## How versions are made

Two tools share the work:

- [commitizen](https://commitizen-tools.github.io/commitizen/) (`cz`) checks that commit messages
  follow [Conventional Commits](https://www.conventionalcommits.org/), and `cz bump` makes a
  release: it works out the next version from the last release tag and the commits since, writes the
  release's section of `CHANGELOG.md`, commits it as `chore(release): <version>` and creates the
  annotated tag `v<version>`. Its settings are `[tool.commitizen]` in `pyproject.toml`. Use it
  through the `poetry do release-*` tasks below.
- [poetry-dynamic-versioning](https://github.com/mtkennerly/poetry-dynamic-versioning) gives every
  build its version from git.

Both read the version from the tags only; no file holds it. `[tool.poetry] version` in
`pyproject.toml` is a placeholder, `0.0.0`, that poetry-dynamic-versioning requires.

```{note}
While a Poetry command runs, poetry-dynamic-versioning writes the build-time version into
`pyproject.toml` and restores the file when the command ends. poethepoet's Poetry plugin ends a
failing `poetry do` task, and `poetry do` without a task, with `SystemExit`, which skips that
restore. So the plugin is limited to the commands that need the version,
`POETRY_DYNAMIC_VERSIONING_COMMANDS=install,sync,build,publish,version`, set in the CI workflows
and in the container image; outside the container, set it in your shell ({doc}`setup`). A
pre-commit hook, `pyproject-version-restored`, fails when `pyproject.toml` is left in the rewritten
state; restore the file with `git checkout pyproject.toml` if it was not changed otherwise.
```

Tags exist only for real releases: final versions and pre-releases (`a`, `b`, `rc`). A commit
without a release tag, also on `main`, releases nothing; its builds are development releases whose
version poetry-dynamic-versioning derives from the last release tag. Nobody tags them.

| Commit                     | Version of the build    |
| -------------------------- | ----------------------- |
| tagged `v0.1.0a1`          | `0.1.0a1`               |
| 3 commits after `v0.1.0a1` | `0.1.0a2.dev3+g9f2c1ab` |
| tagged `v0.1.0`            | `0.1.0`                 |
| 3 commits after `v0.1.0`   | `0.1.1.dev3+g9f2c1ab`   |

After a pre-release the development version counts towards the next pre-release of the same stage;
after a final release, towards the next patch. `dev3` is the number of commits since the tag,
`g9f2c1ab` the abbreviated commit hash. Before the first release tag, builds report
`0.0.1.dev<n>+g<hash>`.

This applies to every way protonotary is built: wheels and sdists, `poetry install` in a checkout,
and installs straight from the repository URL (`pip install git+https://…`). Archive downloads,
which carry no git history, take the version from `.git_archival.json`, which `git archive` fills
in. `protonotary.__version__` and `protonotary --version` read the installed package metadata.

An editable install (`poetry install`) records the version at install time; it does not change with
later commits until the next `poetry install`. Poetry installs the plugin into `.poetry/` in the
repository on the first `poetry install`, which therefore still records the placeholder version; run
it a second time to get the version from git.

(version-spelling)=

## Version spelling: PEP 440 and SemVer

The Python package uses [PEP 440](https://peps.python.org/pep-0440/) versions, because pip, PyPI and
every other Python packaging tool parse, order and compare versions by PEP 440 only. Protonotary's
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

## Commit messages and the changelog

Every commit message follows Conventional Commits, such as `fix(cli): exit 1 on a missing file`. The
commit-msg hook (`pre-commit install`) checks each one with `cz check`, and the `pre-commit`
workflow checks the subject of every commit of a pull request the same way. A pull request merged by
squashing becomes one commit whose message is the pull request's title, so the title must pass too.

`cz bump` writes each release's section of `CHANGELOG.md` from the commits since the previous
release: `feat` under Features, `fix` under Fixes, `perf` and `refactor` under their own headings,
and breaking changes first. Other types, such as `docs`, `test`, `build` and `chore`, stay out of
the changelog. The template is `CHANGELOG.md.j2`.

Hand-written notes for the next release go into `RELEASE_NOTES.md`: a title line, which is dropped,
then Markdown that describes the release for its users. `cz bump` puts them at the top of the new
section and deletes the file in the release commit. Without the file, the section lists the commits
only.

## Procedure

1. **Main.** Check out `main`, pull, and make sure it is green. The release tasks refuse a branch
   other than `main` and changes to tracked files: `cz bump` commits every changed tracked file.

2. **Records.** If the release changes protonotary's record set in `arch/`, raise its version
   (`meta/protonotary/version` in `protonotary.yaml`) and the changed records' revision versions as
   `0.1.0:S0009` says, rebuild `arch/` and commit. Record versions change at releases only
   (`0.1.0:D0015`).

3. **Notes.** Write `RELEASE_NOTES.md` and commit it, e.g. as `docs: release notes for 0.1.0a2`.

4. **Bump.** Each task runs `cz bump`, which writes the changelog section, commits it through the
   pre-commit hooks as `chore(release): <version>` and creates the tag `v<version>`:

   | Task                                | Example                                             |
   | ----------------------------------- | --------------------------------------------------- |
   | `poetry do release-pre`             | `0.1.0a1` → `0.1.0a2` (refuses a final version)     |
   | `poetry do release-stage`           | `0.1.0a2` → `0.1.0b1` → `0.1.0rc1` → `0.1.0`        |
   | `poetry do release`                 | `0.1.0` → `0.1.1`, or `0.2.0` after a `feat` commit |
   | `poetry do release-version 0.2.0a1` | any version, e.g. the first pre-release of a series |

   `release` takes the increment from the commits: `fix`, `perf` and `refactor` give a patch, `feat`
   a minor version, and so does a breaking change before `1.0.0`. It refuses a pre-release as the
   current version; finish a series with `release-stage`. To start a pre-release series, name its
   first version with `release-version`, which refuses a version not in PEP 440's normal form
   (`0.2.0-alpha.1`). To see what `cz bump` would do, run `poetry run cz bump --dry-run` with the
   task's arguments, e.g. `--prerelease beta`.

5. **Push** the commit and the tag:

   ```bash
   git push --atomic origin main v<version>
   ```

6. **Workflow.** The `release` workflow checks that the tag points at a commit on `main` and that
   `CHANGELOG.md` has its section, runs the full test matrix, builds the package and checks that the
   built version equals the tag. It then creates the GitHub Release, with the changelog section as
   its notes and the wheel and the sdist attached, marked as a pre-release for `a`, `b` and `rc`.
   When publishing is enabled (see "One-time setup"), it publishes the same files to PyPI through
   Trusted Publishing. A tag not on `main`, without its changelog section, or on a commit whose
   tests fail, releases nothing.

7. **Check.** Install the release in a fresh virtual environment, from PyPI once it is published
   there (`pip install protonotary==<version>`), else from the GitHub Release's wheel, and run
   `protonotary --version`. pip installs a pre-release by name without `--pre`.

8. **Refresh the records' lock.** The lock in `arch/` records protonotary's version by its release
   part, the release the build leads to: `0.1.0a2` for every commit after `v0.1.0a1`. Right after
   the tag, rebuild `arch/` with that version and commit the lock, so that the records' check passes
   again on the next pull request:

   ```bash
   POETRY_DYNAMIC_VERSIONING_BYPASS=0.1.0a2.dev1 poetry install --only-root
   poetry run protonotary build
   git commit -m "chore(arch): refresh lock" arch/protonotary.lock
   poetry install --only-root
   poetry run protonotary build --check --strict
   ```

   Use the next pre-release after a pre-release tag, the next patch after a final one (`0.1.1.dev1`
   after `v0.1.0`). The last `poetry install` puts back the version from git; the check then exits
   0\. Merge the commit into `main` like any change.

## TestPyPI

Running the `release` workflow manually (workflow dispatch) with the `tag` input left empty builds
the package from the selected branch and publishes it to TestPyPI instead. This is a dry run of the
build and of Trusted Publishing; run it once before the first real release. Package indexes reject
the `+g<hash>` part, so the job publishes the version without it, e.g. `0.1.1.dev3`. TestPyPI
rejects a version that was already uploaded, so a second dispatch from the same commit fails.

TestPyPI is a separate service with its own project names. A successful upload there says nothing
about whether the name is available on PyPI.

## First release

The first release was the pre-release `0.1.0a1`, named explicitly:

```bash
poetry do release-version 0.1.0a1
```

Its notes came from `RELEASE_NOTES.md`. From then on, use the other `poetry do release-*` tasks.

## One-time setup

1. **GitHub environments.** Create the environments `pypi` and `testpypi` in the repository's
   settings; the publishing jobs run in them. Protection rules, such as a required reviewer, are
   optional.

2. **Trusted Publishing.** Configure it before the first upload to each index. For a project that
   does not exist there yet, add a *pending publisher* in the account's publishing settings, with:

   - the PyPI project name of the distribution;
   - owner `jkrenzer`, repository `protonotary.py`;
   - workflow `release.yml`;
   - environment `pypi` on PyPI, `testpypi` on TestPyPI.

   A pending publisher can only be added for a name that is free, so this also shows whether the
   name is available. The package is published as `protonotary`.

3. **Enable publishing.** Set the repository variable `PYPI_PUBLISH` to `true`. Until then, release
   tags create the GitHub Release only, and the `pypi` job is skipped. Publish such a release later
   as "Publishing an existing release" describes.

## Publishing an existing release

A release whose tag was pushed while `PYPI_PUBLISH` was not set, or whose `pypi` job failed, is on
GitHub but not on PyPI. Publish it without a new tag or build:

1. **Start** the `release` workflow manually from `main` (Actions → release → Run workflow) and
   enter the tag, e.g. `v0.1.0a1`, as `tag`.
2. **Checks.** The `pypi-existing` job refuses when `PYPI_PUBLISH` is not `true`, when the tag does
   not exist or does not point at a commit on `main`, when the tag has no published GitHub Release,
   or when that release does not hold exactly one wheel and one sdist of the tag's version.
3. **Upload.** It uploads the GitHub Release's own wheel and sdist, the files the tag push tested
   and built, through Trusted Publishing in the `pypi` environment. PyPI and the GitHub Release then
   carry the same files.

PyPI rejects files that were already uploaded, so a second run for the same tag fails.

## Emergency publishing

`poetry do publish` builds the package and uploads it from your machine with an API token. It
bypasses every check of the `release` workflow: the test matrix, the tag checks and Trusted
Publishing. Use it only when the workflow cannot publish a release that it has tested and built,
from a clean checkout of the release tag.
