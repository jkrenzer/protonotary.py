# Agent instructions

This repository is maintained with multiple AI coding tools. `AGENTS.md` is the single source of
truth; vendor-specific files should only point here.

## Repository index

- `.agents/`: vendor-neutral agent assets; see `.agents/AGENTS.md`.
- `.claude/`: tool-prescribed. `agents` and `skills` are git symbolic links into `.agents/`.
- `.devcontainer/`: tool-prescribed. Dev container built from the `agent` stage of the root
  `Dockerfile`, for local use and Codespaces. Project settings in `config.env`; tie-in points for
  new environments, agent CLIs and MCP servers at the top of `lib.sh`. See
  `docs/developer/environments.md`.
- `.github/`: tool-prescribed. CI workflows, `dependabot.yml` (keeps the SHA-pinned actions current)
  and the Copilot pointer file.
- `.vscode/`: tool-prescribed. Recommended editor extensions; `mcp.json` registers the GitHub and
  Serena MCP servers for VS Code.
- `arch/`: protonotary's own architecture records (decisions, requirements, specifications), managed
  with protonotary itself; see `arch/AGENTS.md`.
- `cla/`: contributor licence agreement records, signing helper and CI check; see `cla/AGENTS.md`.
  The agreements themselves are `CLA.md` and `CLA-entity.md`.
- `docs/`: user and developer documentation, Sphinx with MyST Markdown sources.
- `src/protonotary/`: the package; built-in providers (manifests, models, templates) in `builtin/`.
- `tests/`: pytest test suite.
- `tmp/`: gitignored. Temporary files that are not agent context: generated code, downloads, build
  or test artefacts. Use a subfolder per task.
- `.mcp.json`: registers the `serena` MCP server (`poetry do serena`, needs
  `poetry install --with agents`) and the `protonotary-records` MCP server (`protonotary serve` on
  `arch/`, needs the `mcp` extra: `poetry install --all-extras`).
- `.git_archival.json`: `git archive` fills in its `$Format:` placeholders so archive downloads know
  their version (see `docs/developer/releasing.md`). Leave the placeholders as they are.
- `.poetry/`: gitignored. Poetry installs the poetry-dynamic-versioning plugin here.
- `CLAUDE.md`, `.github/copilot-instructions.md`: thin pointers to this file.

## Rules

### Memory persistence

1. **Memory location.** At the start of a session in a container, make sure your memory lives in a
   subfolder of `.agents/tmp/<your vendor>/` and is correctly symlinked to your default memory
   location.
   1. If your vendor has several agent kinds with differing memory formats, add a subfolder per
      kind: `.agents/tmp/<your vendor>/<kind>/`.
2. **Memory link script.** Keep an idempotent script that creates this link and repairs broken
   setups. Run it at the start of a session.
3. **Before a rebuild.** If a (dev)container rebuild is imminent, make sure your memory is in place
   as described in 1. *Memory location*.

### Context persistence

1. **Session start.** Look for persisted context below `.agents/`, including `.agents/tmp/`:
   hand-off documents, work-state records, work boards, plans and notes.
   1. Tell the user briefly which context you found and picked up.
   2. If something is obviously missing — a hand-off refers to a file that does not exist, or a
      record stops mid-task — ask the user about it.
2. **While you work.** Persist relevant context, plans and progress, so another agent or session can
   pick up where you left off. Always record where things live.
   1. Session-bound context — hand-offs, work boards, plans, notes — goes below `.agents/tmp/`. It
      is gitignored and stays on this machine. Other temporary files go below `tmp/` (see the
      index).
   2. Context that shapes the work of future agents or sessions is preserved in git, in the fitting
      subfolder of `.agents/` (usually `.agents/context/`).
   3. Judge carefully what is important and long-lived enough for git history. Before preserving
      anything in git, give the user an overview and ask for approval.
3. **Sensitive material.** **Never** preserve credentials, personal information about users, or
   other sensitive material in git history.
   1. Record instead how another agent can reacquire it, e.g. by asking the user to log in or to
      provide a token.
   2. The *only* exception is material encrypted with a credible encryption tool, where only the
      ciphertext is committed to git or stored in Git LFS.

### Working alongside other sessions

Several agent sessions may work in this tree at the same time. Reduce the risk of collisions:

1. **Task folders.** Put your temporary files in a subfolder named after your task, e.g.
   `.agents/tmp/<task>/` and `tmp/<task>/`, not loose in the shared folder.
2. **Shared documents.** In documents several sessions edit, add your content as its own section or
   entry instead of rewriting what others wrote.
3. **Small edits.** Re-read a file right before you change it, and keep edits small and targeted
   rather than rewriting whole files.
4. **Tree-wide commands.** Do not run commands that write across the whole tree (`poetry do format`,
   `poetry do prek`, formatters on `.`) while other sessions are active. Limit them to the files you
   changed, e.g. `pre-commit run --files <paths>`.
5. **Others' files.** Files that appear or change without your doing belong to someone else: do not
   revert, move or reformat them. Tell the user instead.

### Folder documentation

1. **Own purpose.** A folder with a purpose of its own includes a `README.md` and an `AGENTS.md`.
2. **Customary purpose.** A folder whose purpose is customary (`src/`, `tests/`, `docs/`) gets only
   a short description in its parent's index.
3. **Tool-prescribed layout.** A folder whose layout a tool prescribes gets no `README.md` or
   `AGENTS.md` of its own; its parent describes it instead. The tool may read every file in it —
   Markdown files in `.agents/agents/` are loaded as subagent definitions.
4. **Folder index.** A folder's `AGENTS.md` indexes the folder and states folder-specific rules.
5. **Progressive loading.** Read parent instructions first, then descend.
6. **Overrides.** A child rule can override a parent rule only when it names the overridden rule and
   explains why the override is required.

### Git and commiting

1. **Explicit request.** Never commit, push, rebase, or create branches unless explicitly requested.
2. **Proposing commits.** Propose commits only after requested work is complete and verified.
3. **Commit messages.** Use Conventional Commits and validate with `cz check` (commitizen).

### Markdown writing

1. **Line length.** Keep lines at 100 characters unless a longer line is unavoidable.
2. **Structure.** Use consistent heading levels and fenced code blocks with language hints.
3. **Files for agents.** Write and style files that agents read as described in
   `.agents/context/agent-file-style.md`: distinct headings, short sections, numbered rules with
   bold topics, and references that give numbers plus words.

## Tooling notes

1. **GitHub.** Use the GitHub MCP server or the `gh` CLI to read issues, pull requests and other
   GitHub information that touches or is touched by your work.
2. **Source code.** Use the Serena MCP server for retrieving non-trivial information about source
   code and for editing it; see *Serena* below.
3. **Dependencies.** Use Poetry for dependency management and virtual environments.
4. **Routine tasks.** Use `poe` tasks for routine formatting, linting, testing, docs, and release
   actions.
5. **Pre-commit.** Run pre-commit hooks before proposing commits.
6. **Markdown.** Retrieve parts of Markdown files with `mdq` and the lookup helpers instead of
   reading whole files; see *mdq* to *Markdown formatting* below and
   `.agents/context/agent-file-style.md`.

### Serena

1. **What it is.** Serena is an MCP server for symbol-level code navigation and editing, backed by
   language servers. Start it with `poetry do serena` (needs `poetry install --with agents`);
   `.mcp.json` and `.vscode/mcp.json` register it.
2. **First use.** Read Serena's initial instructions (`initial_instructions` tool) before first use
   in a session.
3. **When to use it.** Prefer Serena over reading whole files for code: find symbols, overviews of a
   file's symbols, references to a symbol; edit by symbol (replace a body, insert before or after a
   symbol).
4. **When not to.** Use plain reads and text search for non-code files, for very small files, and
   when you need the exact text around a line.
5. **Configuration.** It lives in `.serena/project.yml`, which is gitignored and so local to this
   checkout. Only the `python` language server is configured.
6. **Troubleshooting.** If you get no or wrong results, check that `pyrightconfig.json` exists
   (`poetry do pyright-config` writes it) and that the files are not gitignored; Serena skips
   gitignored files.

### Language servers for more file types

1. **Need.** If you work a lot with a file type Serena does not cover yet (shell scripts, YAML,
   TOML, Markdown, Jinja templates, ...), check whether Serena supports a language server for it.
2. **Worth it.** Add one only if the amount of work with these files warrants it; for a few edits,
   text search and `mdq` are enough.
3. **Installing.** Ask the user before installing. Make the setup survive a container rebuild:
   1. Language servers that Serena downloads itself only need an entry in `language_servers`.
   2. System binaries go into the `Dockerfile`.
   3. Record the change in `docs/developer/setup.md`, because `.serena/project.yml` is not in git.

### mdq

1. **Use.** Use `mdq` to extract Markdown sections, list items, links or tasks instead of reading
   whole files, e.g. `mdq '# Rules | 1. "Never"' AGENTS.md`.
2. **Headings.** Headings are selected by their text, at any level: `# Memory persistence`, not
   `### …`.
3. **Quoting.** Quote text that contains `.`, `/` or spaces: `1. ".agents/"`.
4. **List items.** A selected list item comes with all its sub-items. There is no selector by item
   number. `1. …` selects items of ordered lists, `- …` items of bullet lists.
5. **Output.** Read the default Markdown output yourself; it is smaller and clearer than `-o json`.

### jq

1. **Use.** Use `jq` to query and transform JSON: tool output, `.json` and `.ndjson` files, `gh`
   results.
2. **Narrow output.** Select only the fields you need (`jq -c '.items[] | {title, url}'`) instead of
   reading whole documents.

### Combining mdq and jq

1. **Scripts and special cases.** Pipe `mdq -o json` into `jq`: exact fields (heading `depth` and
   `title`, link URLs, task states) or items by position. For the common lookups, use the helpers in
   *Markdown lookup helpers* instead.

### Markdown lookup helpers

1. **Links with fragments.** For links like `AGENTS.md#memory-persistence`, use
   `.agents/scripts/md_section.py` instead of reading the whole file. It prints every section the
   fragment matches, each after a line `==> FILE:LINE: ## Title [how it matched]`:

   ```bash
   .agents/scripts/md_section.py 'AGENTS.md#rules' -q '1. "Never"'
   ```

   1. `-i` also matches explicit heading ids: `{#id}`, a MyST label `(id)=`, `<a id="id">`.
   2. `-q SELECTOR` narrows each section with `mdq`; `-l` lists a file's headings and slugs.
   3. Several references fit in one call. Pass paths from the repository root: a link inside a file
      is relative to that file.
   4. If several headings match, all are printed; decide from the link's context which one is meant.
      `--raw` prints the bare section and exits with 4 when the match is not unique.

2. **List item references.** For references like "1.2.1 in section X" or "(2).1", use
   `.agents/scripts/md-list-item.sh`. The section is a heading text or a link fragment. Pass a few
   words of the item with `-w`, so a shifted list fails instead of returning the wrong item:

   ```bash
   .agents/scripts/md-list-item.sh -w "memory" AGENTS.md '#memory-persistence' 1
   ```

3. **Exit codes.** Both helpers exit with 0 when found, 1 when nothing matches, 2 on a usage error
   and 4 when a fragment is ambiguous where one section is needed; `md-list-item.sh` exits with 3
   when the `-w` words are missing. Run them without arguments or with `--help` for usage.

### Markdown formatting

1. **Formatter.** mdformat formats Markdown with the settings in `.mdformat.toml`: lines wrapped at
   100 characters, ordered lists renumbered, LF line endings. pymarkdown lints with matching rules.
2. **Changed files only.** Run it from the repository root on the files you changed, e.g.
   `poetry run mdformat AGENTS.md`, or `pre-commit run --files <paths>`. Never on `.` while other
   sessions are active.
3. **No `poetry -C` from elsewhere.** `poetry -C <repo> run mdformat <file>` resolves `<file>`
   against the repository, not your current folder: it formats the repository's file of that name,
   not your copy.
4. **Check after formatting.** mdformat only re-wraps and renumbers, but renumbering changes item
   numbers. Check references to numbered items in the files you formatted.
