# Running the tests

```bash
poetry do test
```

The tests live in `tests/` and run with pytest. CI runs them on every supported Python version, 3.11
to 3.14, against the editable install, and once more against the built wheel, installed as a user
would get it.

`poetry do test` spreads the tests over all cores with pytest-xdist (`pytest -n auto`). For a
debugger, `-x` or output that follows the test order, run them in one process:

```bash
poetry do test-serial
poetry do test-serial tests/test_cli.py -x
```

Every test works in its own `tmp_path`, which is also its working folder, so tests can run in any
order and in parallel. Keep new tests that way: do not write into the repository or share state
between tests through files or module globals.

## Golden files

`tests/fixtures/sample/` is a sample project and `tests/golden/sample/` the documents protonotary
renders from it, byte for byte. `test_rendering.py::test_golden` renders the fixtures and compares.
A change that alters the output on purpose, such as a template change or an upgrade of a library
that shapes the output, rewrites the golden files:

```bash
poetry do golden
```

Review the diff of `tests/golden/` and commit it with the change. A changed output is a change for
the users' documents too, so pair it with a version bump (`0.1.0:R0016`).

## Documentation and records

CI also builds this documentation without warnings and checks protonotary's own records in `arch/`
on every pull request. Run the same locally:

```bash
poetry do docs
poetry run protonotary build --check --strict
poetry run protonotary doctor
```

The records' lock includes the Python version, so the check uses Python 3.14, as the dev container
does. The pre-commit hook `records-lock` (`arch/check_lock.py`) makes the same check before a commit
that touches `arch/`, `src/protonotary/` or the dependencies. It first compares the installed
protonotary with the release git leads to: an editable install made on a release tag keeps that
tag's version, and its lock then differs from CI's. When it says so, run
`poetry install --only-root`, then `protonotary build`. Rebuild `arch/` after changing code in
`src/` ({doc}`design-records`).
