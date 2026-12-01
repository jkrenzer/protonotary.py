# Writing files for agents

How to write and style files that agents read: `AGENTS.md` files, context snippets, skills, agent
definitions, hand-offs, plans and notes. It is for agents and for people writing such files. The
goal is that a reader finds the one part they need with a single, small lookup. Repository-wide
rules (`/AGENTS.md`) apply on top and are not repeated here.

## Why it matters

1. **Reads cost twice.** Everything an agent reads stays in its context and is processed again on
   every later turn. A whole-file read to find one rule pays for the whole file many times.
2. **Searches cost round trips.** A grep followed by a guessed read is two or three tool calls. A
   file that a structural query can address answers in one.
3. **Ambiguity costs mistakes.** A rule that is hard to locate or to refer to gets misquoted, missed
   or applied to the wrong case.

## Structure

1. **One topic per section.** Give each topic its own heading. A reader should be able to pull a
   section and get everything about that topic, and nothing else.
2. **Distinct heading titles.** Make each title unique within its file and specific enough to search
   for: "Memory persistence", not "Notes" or "Other". Tools select headings by their text.
3. **Stable heading titles.** Other files and agents refer to sections by title. Rename a heading
   only for a good reason, and update the references when you do.
4. **Short sections.** Keep a section to what fits one screen, roughly 40 lines. Split a longer one
   into subsections, so a lookup returns only the part needed.
5. **Short files.** When a file grows past a few hundred lines or mixes audiences, split it and
   leave an index that points to the parts. A folder's `AGENTS.md` is that index for its folder.
6. **Key point first.** Open a section or item with its rule or answer; follow with reasons, details
   and exceptions. A reader who stops after the first sentence should still act right.
7. **No duplication.** State a rule in one place and link to it elsewhere. Copies drift apart, and a
   reader cannot tell which one wins.
8. **Tables for lookups.** Use a table when readers look up one row by a key (a role, a command, a
   file). Use lists for rules and procedures.
9. **Optional short intro.** You may add a brief introduction to a section stating the purpose or
   rationale behind it and the reasonable interconnections with your keypoints.

## Lists

1. **Numbered multi-level lists for rules.** Number the items, so they can be referred to, and nest
   sub-points under the item they belong to.
2. **Bold topic first.** Start each first-level item with a bold topic of a few words, ending in a
   full stop: `1. **Memory location.** At the start of a session ...`. The topic is the catch phrase
   a reference can quote and a search can find.
3. **Indent by the content offset.** Indent sub-items to where the parent item's text starts: 3
   spaces under `1.`, 2 spaces under `-`. With less, Markdown parsers do not nest the item, and
   numbered references point at the wrong item.
4. **Bullets for unordered sets.** Use `-` lists where order and references do not matter, e.g. a
   list of examples or of files.
5. **One rule per item.** Split an item that states two rules, so each can be referred to and
   changed on its own.

## References

1. **Numbers plus words.** A reference to a section or list item gives the number and its catch
   phrase or a few of its words: "1. *Memory location* in *Memory persistence*", not "1. above".
   Numbers shift when items are added or removed; the words show which item was meant and let a tool
   find it.
2. **Name the section.** Say which section and, outside the file, which file: "*Lists*, 3. *Indent
   by the content offset*, in `.agents/context/agent-file-style.md`".
3. **No bare "above" or "below".** In a file, "above" depends on where the reference sits and breaks
   when text moves. Name the target instead. In a conversation, "above" is fine.
4. **Links for files.** Refer to files by their repository path, so a reader can open them directly.
   1. For files supporting header ids (Markdown, HTML...) use links with fragments to point the
      reader to the right section.
   2. Name the section in the link text, so the reference stays readable and findable when the
      fragment goes stale: `[Memory persistence](AGENTS.md#memory-persistence)`. Fragments are
      GitHub-style heading slugs; use an explicit id only where a tool needs one.

## Formatting

1. **Line length.** Keep lines at 100 characters unless a longer line is unavoidable, e.g. a URL.
2. **Line endings.** Use LF line endings. CRLF files carry an invisible character at each line end,
   which breaks exact matches on copied text.
3. **Code blocks.** Use fenced code blocks with a language hint (`bash`, `yaml`, `python`).
4. **Emphasis.** Use bold for topics and for words that must not be missed (**Never**), italics for
   names of sections and items. Do not bold whole sentences.
5. **Plain wording.** Write short sentences in plain words. Say who does what: "Ask the user before
   installing", not "Installation should be confirmed".

## Retrieval tooling

The *Tooling notes* in `/AGENTS.md` describe the tools; this is how files written as above pay off
with them.

1. **Sections with `mdq`.** `mdq '# Memory persistence' AGENTS.md` returns one section, whatever its
   heading level, instead of the whole file. Distinct heading titles make this reliable.

2. **List items with `mdq`.** `mdq '# Rules | 1. "Never"' AGENTS.md` returns the numbered items of a
   section that contain a phrase, with their sub-items. Use `- "…"` for bullet items. Bold topics
   give such queries a phrase to match.

3. **Positional references.** `.agents/scripts/md-list-item.sh` resolves "1.2.1 in section X". Pass
   the catch phrase with `-w`, so a shifted list fails instead of returning the wrong item:

   ```bash
   .agents/scripts/md-list-item.sh -w "memory" AGENTS.md "Memory persistence" 1
   ```

4. **Links with fragments.** `.agents/scripts/md_section.py 'AGENTS.md#memory-persistence'` returns
   the section a link points to, in one call, with its file and line. Add `-i` to match explicit
   ids, `-q '1. "Never"'` to narrow the section with an `mdq` query. If several headings match, it
   prints all of them; pick the right one from the context of the link. `md-list-item.sh` takes a
   fragment as its section too: `AGENTS.md '#memory-persistence' 1`.

5. **Scripts with `mdq` and `jq`.** For checks and scripts, pipe `mdq -o json` into `jq` to get
   exact fields: heading levels and titles, link URLs, task states. Read the plain Markdown output
   yourself; the JSON is larger.

6. **Code with Serena.** For source code, use Serena's symbol tools instead of whole-file reads.
   Keep this guide's structure rules for the Markdown around the code.

## Checklist

Before you hand over a file written for agents, check:

1. **Findable.** Every topic has its own, distinct heading.
2. **Small.** No section runs much past a screen; no file mixes unrelated audiences.
3. **Referable.** Rules are numbered, with a bold topic on each first-level item.
4. **Nested correctly.** Sub-items are indented to the parent's text; `mdq` or `md-list-item.sh`
   resolves a sample reference.
5. **Clear references.** Every reference gives numbers plus words, and names its section.
