# scripts folder guide

Keep scripts minimal, auditable, and vendor-neutral.

## Index

- `README.md`: human-facing overview.
- `claude-memory-link.sh`: keeps Claude Code's auto-memory in `.agents/tmp/claude/memory/` and links
  Claude's default location to it; idempotent, run at session start and before a rebuild.
- `md-list-item.sh`: looks up a Markdown list item by position ("1.2.1 in section X") with `mdq` and
  `jq`; the section by heading text or link fragment; optional word check against shifted lists. Run
  without arguments for usage.
- `md_section.py`: prints the Markdown sections a link fragment points to
  (`AGENTS.md#memory-persistence`), all of them if several headings match; `-i` explicit heading
  ids, `-q` an `mdq` query on each section, `-l` lists a file's headings and slugs. `--help` for
  usage.
- `pyright_config.py`: points pyright at the project venv via the gitignored `pyrightconfig.json`;
  run as `poetry do pyright-config`, and before every `poetry do serena`.
- `savepoint.sh`: named save point of the whole working tree as a stash entry, without touching the
  working tree or the index; see `../context/coworking.md`.
- `usage-sample.sh`: records one Claude usage sample (5-hour and weekly window) from `caut` to
  `.agents/tmp/coworking/usage.ndjson` for pacing; see `../context/coworking.md`.
