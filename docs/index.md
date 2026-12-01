# protonotary documentation

Protonotary keeps a project's records, such as decisions, requirements and specifications, as
validated data and renders them into Markdown documents: one per record, plus a core document per
kind that introduces and indexes its records. Builds are incremental and deterministic: only
documents whose inputs changed are rendered again, and the same input gives the same bytes.

```{note}
This is an alpha release, `0.1.0a1`. The command line is complete for this stage; the data format,
the configuration and the commands may still change before `0.1.0`. The MCP server is planned for
`0.1.0a2`. The [changelog](https://github.com/jkrenzer/protonotary.py/blob/main/CHANGELOG.md) lists
what each release brings.
```

The documentation has two parts:

- [User documentation](user/index.md) is for people who install protonotary and use it on their own
  records.
- [Developer documentation](developer/index.md) is for people who work on protonotary itself.

```{toctree}
---
hidden:
maxdepth: 2
---
user/index
developer/index
```
