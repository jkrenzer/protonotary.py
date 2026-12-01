# Design records

Protonotary's own design decisions, requirements and specifications are kept as records, managed
with protonotary itself. They are its first user: a gap the records run into is a gap in
protonotary.

## Where they live

- `arch/data/`: the records as data, one YAML file per kind (`decisions.yaml`, `requirements.yaml`,
  `specifications.yaml`). This is the source of truth.
- `arch/decisions/`, `arch/requirements/`, `arch/specifications/`: the documents protonotary renders
  from the data, one per record (`D0017-…md`), plus each kind's core document (`D0000`, `R0000`,
  `S0000`), which states the kind's rules and indexes its records.
- `arch/protonotary.lock`: what the last build saw.
- `protonotary.yaml` in the repository root: the data file that names each kind's data file and the
  output folders.

## Changing a record

Edit the record in `arch/data/`, never a rendered document, then render and check:

```bash
poetry run protonotary build
poetry run protonotary build --check --strict
poetry run protonotary doctor
```

Commit the data, the documents and the lock together. CI runs the check and `doctor` on every pull
request ({doc}`testing`).

- **IDs.** A record keeps its ID for life: `D` for decisions, `R` for requirements, `S` for
  specifications, four digits, numbered on. Cite a record from code, commit messages and other
  documents by its absolute ID, `0.1.0:D0017`.
- **States.** A decision taken while implementing, and not yet confirmed by the maintainer, has the
  state `proposed`; only the maintainer accepts it.
- **Links.** `addresses` (decision to requirement) and `addressed_by` (requirement to decision) are
  kept in both directions; `doctor` reports a one-sided link.
- **Revisions.** A changed record gets a new entry under `revisions`. Record versions only increase
  at a release of the record set, not with every change (`0.1.0:D0015`).

The lock records protonotary's own version and, for an editable install, a digest of its source. A
change in `src/` therefore makes the lock stale until `arch/` is built again; rebuild after code
changes, and after each release tag ({doc}`releasing`).
