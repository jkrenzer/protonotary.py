# Overriding templates

Protonotary renders records with Jinja2 templates. It ships a built-in template set and lets a
repository override individual templates with its own. This page explains where the built-in
templates live, how a repository provides overrides, and what a template can read.

## Where the templates live

The built-in provider `builtin.jkrenzer` ships one template per kind and document type:
`decision.md.j2` and `decision-core.md.j2`, likewise for requirements and specifications, plus the
shared `_macros.md.j2` and `_core.md.j2`. A template is addressed as `<provider>/<file>`, such as
`builtin.jkrenzer/decision.md.j2`; `protonotary schema config` shows each kind's defaults under
`kinds.<kind>.templates`.

## Overriding a template

Put your templates into a local provider: a folder in the project with a manifest,
`protonotary-provider.yaml`, that names the provider and its template folder:

```yaml
# templates/protonotary-provider.yaml
_api:
  version: "0.1.0"
  kind: protonotary_provider
name: local
version: 1.0.0
templates:
  directory: my # templates/my/decision.md.j2
```

Declare the provider and point the kind's template at it:

```yaml
config:
  protonotary:
    providers:
      - name: local
        path: templates
    kinds:
      decisions:
        templates:
          records: local/decision.md.j2 # core_document for the core document
```

An override template can import the built-in macros,
`{% import "builtin.jkrenzer/_macros.md.j2" as m %}`. Protonotary adds the front matter itself.
Changing a template rebuilds the documents that use it; `protonotary providers` lists the local
provider, and `explain` names `templates` as the part that moved. The lock and the snapshot can
never be written over a template: such a path is refused (exit 1).

## Reading other records

A template sees its own record's data, `data_hash`, the record set's version as `meta.version`, the
record's `absolute_id`, and under `refs.<field>` what each reference field declares with `depends`:
the ID only (`id`, the default), also the target document's `file_name`, `path` and `absolute_id`
(`name`), or also the target's data (`data`). A template cannot read more than that, and a document
rebuilds exactly when what it reads changes. Data references reach one hop: references inside a
target's data are IDs only. Following chains of data references is deferred to a later version.

Every reference field of the record is present under `refs`, as an empty list when the field holds
no reference, so `{% for p in refs.partners %}` needs no guard.

## References to other records

A reference field holds record IDs, such as `addresses: [R0001]`. A bare ID means the current
version of the record set, and so does an absolute ID of the current version (`0.1.0:R0001`).
Protonotary checks every such value against the current records and fails the build when one names
no record. An absolute ID of an older version is a historic reference: it is not checked, and the
build warns about it. In `refs.<field>`, every entry carries `historic` and `version`; for a
historic reference whose ID still exists, `current` holds that record's `id`, `file_name`, `path`
and `absolute_id`, so a template can link to it or mark the reference as outdated.

A reference may also name a record by its `uuid` (see {ref}`record identity <record-identity>`),
which stays valid when the record's ID changes. In `refs.<field>`, such an entry has the record's
current ID as `id` and the `uuid` as written as `ref`; a `uuid` that names no record fails the build
like an unknown ID.

A value counts as a record ID when it names an existing record of any kind, or when it matches the
ID pattern of a kind. The built-in kinds have patterns (`D0001`, `R0001`, `S0001`). A kind a
provider declares with `fields` has one only when its manifest gives `id_pattern`, such as
`id_pattern: "I[0-9]{4}"`; every record ID of the kind must then match it. Without `id_pattern`, a
reference to an existing record of the kind resolves as usual, but a typo in one is taken for an
external identifier, so declare the pattern.

A reference to something outside the project must never look like a local ID: write it as
`<project>:<version>:<id>`, such as `other-project:1.0.0:D0001`, or as a URL. An external reference
that looks like an internal one would be easy to misread, and a typo in an internal one would go
unnoticed.

## When a template fails

A template that fails while rendering, such as a division by zero, a `required_text` or
`required_list` filter that rejects its value, a name it does not define, or an included template
that does not exist, ends the command with exit 1 and a message naming the template and the record.
A template file that is not UTF-8 text is refused the same way. Nothing is written.

## File names

A record's document is named by its kind, for the built-in kinds `<ID>-<short title or title>.md`.
Every document path must work on every platform, so the build refuses (exit 1, before writing) a
file name that is not a single name (an ID holding `/` or `\`), a name Windows refuses (a reserved
device name such as `CON` or `LPT1`, a character such as `:` or `?`, a trailing space or dot), a
name longer than 255 bytes, or a path longer than 240 characters relative to the project root. Give
a long title a `short_title`.
