#!/usr/bin/env python3
"""Print the Markdown sections that link fragments point to, e.g. `AGENTS.md#memory-persistence`.

A fragment matches a heading when it equals the heading's GitHub-style slug: lowercase, inline
markup and punctuation dropped, spaces as hyphens. Repeated headings get `-1`, `-2`, ... as on
GitHub. A fragment also matches every heading whose plain slug it is, so `#faq` returns all "FAQ"
sections and `#faq-1` both the second "FAQ" and a heading "FAQ 1". All matches are printed; the
caller picks the right one.

With `-i`, fragments also match explicit heading ids: `{#id}` at the end of a heading, a MyST
label `(id)=` on the line before it, or an HTML anchor `<a id="id">` / `<a name="id">` in it.

Each match prints as a marker line, `==> FILE:LINE: ## Title [how it matched]`, followed by the
section verbatim, up to the next heading of the same or a higher level. With `-q SELECTOR`, the
section is piped through `mdq SELECTOR` instead, e.g. `-q '1. "Never"'` for matching list items.

Usage:   md_section.py [-i] [-q SELECTOR] [--raw] FILE#FRAGMENT...
         md_section.py -l [-i] FILE    (list headings with their slugs and ids)
Example: md_section.py 'AGENTS.md#memory-persistence'
Exit:    0 found, 1 a reference matched nothing, 2 usage error, 4 --raw with several matches.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ATTR_ID = re.compile(r"[ \t]*\{[^}]*#([^\s}]+)[^}]*\}$")
MYST_LABEL = re.compile(r"^\(([^()\s]+)\)=\s*$")
HTML_ANCHOR = re.compile(
    r"""<a\s[^>]*\b(?:id|name)=["']([^"']+)["'][^>]*>(?:\s*</a>)?""", re.I
)


@dataclass
class Heading:
    line: int  # 1-based
    level: int
    text: str  # as written, closing hashes removed
    slug: str = ""  # with GitHub's -1, -2 suffix for repeats
    base_slug: str = ""
    literal_slug: str = (
        ""  # slug with a {#id} attribute kept as text, as GitHub renders it
    )
    ids: list[str] = field(default_factory=list)
    end: int = 0  # 1-based, inclusive


def plain(text: str) -> str:
    """Approximate the rendered text of inline Markdown."""
    text = HTML_ANCHOR.sub("", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links and images
    text = re.sub(r"<[^>]+>", "", text)  # other inline HTML
    return re.sub(r"[`*]|(?<!\w)_+|_+(?!\w)", "", text)  # code, emphasis


def slugify(text: str) -> str:
    """GitHub's heading slug (github-slugger) of the rendered heading text."""
    return re.sub(r"[^\w\- ]", "", plain(text).strip().lower()).replace(" ", "-")


def parse(path: Path) -> tuple[list[str], list[Heading]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    headings: list[Heading] = []
    fence = ""
    for number, raw in enumerate(lines, 1):
        line = raw.rstrip("\r")
        if fence:
            if line.lstrip().startswith(fence):
                fence = ""
            continue
        if m := FENCE.match(line):
            fence = m.group(1)
            continue
        if m := HEADING.match(line):
            text = CLOSING_HASHES.sub("", m.group(2) or "")
            heading = Heading(number, len(m.group(1)), text, literal_slug=slugify(text))
            if a := ATTR_ID.search(text):
                heading.ids.append(a.group(1))
                text = text[: a.start()]
            heading.ids += HTML_ANCHOR.findall(text)
            previous = next(
                (
                    lines[i].strip()
                    for i in range(number - 2, -1, -1)
                    if lines[i].strip()
                ),
                "",
            )
            if label := MYST_LABEL.match(previous):
                heading.ids.append(label.group(1))
            heading.base_slug = slugify(text)
            headings.append(heading)
    seen: dict[str, int] = {}
    for heading in headings:
        count = seen.get(heading.base_slug, 0)
        heading.slug = (
            heading.base_slug if count == 0 else f"{heading.base_slug}-{count}"
        )
        seen[heading.base_slug] = count + 1
    for i, heading in enumerate(headings):
        nxt = next(
            (h.line for h in headings[i:][1:] if h.level <= heading.level),
            len(lines) + 1,
        )
        end = nxt - 1
        # Blank lines and the next heading's MyST label belong to the next section.
        while end > heading.line and (
            not lines[end - 1].strip()
            or (nxt <= len(lines) and MYST_LABEL.match(lines[end - 1]))
        ):
            end -= 1
        heading.end = end
    return lines, headings


def matches(
    headings: list[Heading], fragment: str, ids: bool
) -> list[tuple[Heading, str]]:
    wanted = urllib.parse.unquote(fragment)
    found = []
    for heading in headings:
        how = []
        if heading.slug == wanted.lower():
            how.append("slug")
        elif heading.base_slug == wanted.lower():
            how.append("slug without repeat suffix")
        elif heading.literal_slug == wanted.lower():
            how.append("slug with id text")
        if ids and wanted in heading.ids:
            how.append("id")
        if how:
            found.append((heading, ", ".join(how)))
    return found


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n", maxsplit=1)[0],
        epilog="Exit: 0 found, 1 a reference matched nothing, 2 usage error, "
        "4 --raw with several matches.",
    )
    parser.add_argument("refs", nargs="+", metavar="FILE#FRAGMENT")
    parser.add_argument(
        "-i", "--ids", action="store_true", help="also match explicit heading ids"
    )
    parser.add_argument(
        "-q", "--query", metavar="SELECTOR", help="pipe each section through mdq"
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="print the section only, no marker line; fails on several matches",
    )
    parser.add_argument(
        "-l",
        "--list",
        action="store_true",
        help="list the headings of FILE with slugs and ids",
    )
    args = parser.parse_args()

    status = 0
    for ref in args.refs:
        name, _, fragment = ref.partition("#")
        path = Path(name)
        if not path.is_file():
            print(f"no such file: {name}", file=sys.stderr)
            return 2
        lines, headings = parse(path)
        if args.list:
            for h in headings:
                extra = f" ids: {', '.join(h.ids)}" if args.ids and h.ids else ""
                print(f"{name}:{h.line}: {'#' * h.level} {h.text}  [#{h.slug}]{extra}")
            continue
        if not fragment:
            print(
                f"no fragment in {ref}; use FILE#FRAGMENT, or -l to list",
                file=sys.stderr,
            )
            return 2
        found = matches(headings, fragment, args.ids)
        if not found:
            print(f"{ref}: no heading matches", file=sys.stderr)
            status = 1
            continue
        if args.raw and len(found) > 1:
            for h, how in found:
                print(
                    f"{name}:{h.line}: {'#' * h.level} {h.text} [{how}]",
                    file=sys.stderr,
                )
            print(f"{ref}: {len(found)} headings match", file=sys.stderr)
            return 4
        for h, how in found:
            start = h.line - 1
            stop = h.end
            text = "\n".join(lines[start:stop]) + "\n"
            if args.query:
                result = subprocess.run(
                    ["mdq", args.query],
                    input=text,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                text = result.stdout or f"(mdq: no match for {args.query})\n"
            if not args.raw:
                print(f"==> {name}:{h.line}: {'#' * h.level} {h.text} [{how}]")
            sys.stdout.write(text)
            if not args.raw:
                print()
    return status


if __name__ == "__main__":
    sys.exit(main())
