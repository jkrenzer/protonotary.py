# Quickstart

This page sets up records in a repository and renders them for the first time. It assumes
protonotary is installed ({doc}`installation`).

## Where the project lives

Protonotary works on a project: a data file, `protonotary.yaml`, and the documents it renders. The
project root is the folder that holds the data file, unless you name another one or choose the
nearest folder upwards with a `pyproject.toml` or a `.git`. Put `protonotary.yaml` at the repository
root. Every path protonotary reads or writes is relative to the root and stays inside it
({ref}`project-root`).

Protonotary runs the Python code the project names, such as local providers and models, whenever it
opens the project, also for commands that only read ({ref}`project-code-runs`).

## The first records

Create `protonotary.yaml` with the decisions' core document, which introduces the kind and indexes
its records, and one decision record:

```yaml
_api:
  protonotary:
    version: "0.3.0"
    kind: project_records
decisions:
  core:
    id: D0000
    title: Decision records
    short_title: Decisions
    description: How this project records its decisions.
    author: Jane Doe
    state: accepted
    revisions:
      - version: 1.0.0
        date: 2026-11-28
        description: First version.
    introduction: Each decision record states one decision, its context and its consequences.
    rule_sets:
      - scope: All decisions
        rules:
          - Record a decision before you implement it.
  records:
    - id: D0001
      title: Keep the records as data
      short_title: Records as data
      description: The records live in protonotary.yaml and are rendered into Markdown.
      author: Jane Doe
      state: accepted
      revisions:
        - version: 1.0.0
          date: 2026-11-28
          description: First version.
      context: Hand-written decision documents drift apart in form and in content.
      decision:
        - Keep every decision as data in protonotary.yaml and render it with protonotary.
      consequences:
        - The documents in arch/decisions are generated; edit the data, not the documents.
```

`_api` names the format of the data file. Each further top-level section is a record kind:
`decisions`, `requirements` and `specifications` come with protonotary. The fields above are the
required ones; `protonotary schema decisions` prints the schema of a decision record with every
field and its description, and `protonotary schema adr-core` the one of the core document.

## Rendering

```console
$ protonotary build
new  arch/decisions/D0000-decisions.md
new  arch/decisions/D0001-records-as-data.md
updated  protonotary.lock
gave 2 item(s) a uuid, written into protonotary.yaml: decisions.D0000, decisions.D0001
```

The build writes one document per record into the kind's folder, `arch/decisions`, and records in
`protonotary.lock` what each document was rendered from. It also gives every record a `uuid`, its
stable identity, and writes it into `protonotary.yaml` below the record's `id`. Never edit a `uuid`,
and drop it when you copy a record to start a new one (see
{ref}`record identity <record-identity>`). It also creates `.protonotary/`, its state tree for write
journals and backups, which ignores itself in git. Commit `protonotary.yaml`, the documents and the
lock.

`protonotary build --check` compares the documents with the data without writing; exit code 0 means
they match. `protonotary doctor` checks the project as a whole; a record that no other record
references is a note, not a problem.

## Changing a record

Edit the data, never the documents: the next build overwrites them. After changing D0001's
`context`, the check reports what is out of date and exits with 3:

```console
$ protonotary build --check
unchanged  arch/decisions/D0000-decisions.md
changed  arch/decisions/D0001-records-as-data.md
stale  protonotary.lock
$ protonotary explain D0001
arch/decisions/D0001-records-as-data.md (decisions, records)
  sources: protonotary.yaml
  data: the record's own data changed
$ protonotary build
```

The build renders only the documents whose inputs changed. A new record under `records` gets its own
document and a `uuid`, and the core document lists it.

## Next steps

- Add requirements and specifications as `requirements` and `specifications` sections, each with a
  `core` and `records`; `protonotary schema arr` and `protonotary schema asr` show their fields.
- Keep a kind's data in a file of its own, change its output folder or its templates:
  {doc}`configuration`.
- Change how documents look: {doc}`templates`.
- Check documents with a linter of your choice: {ref}`formatter-and-linter`.
- Every command and exit code: {doc}`cli`.
