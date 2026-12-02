#!/usr/bin/env bash
# Looks up a list item by position, e.g. "1.2.1 in section X", and prints that item's own text.
# Positions are 1-based and count items as they appear, for ordered and bullet lists alike.
# Usage:   md-list-item.sh [-l LIST] [-w WORDS] [-j] [-i] FILE SECTION REF
#   SECTION  heading text, or a link fragment such as #memory-persistence (see md_section.py)
#   REF    item path: 1.2.1, (2).1 or 2.1. (parentheses and a trailing dot are ignored)
#   -l     which list in the section, if it holds several (default 1)
#   -w     words the item should contain; exits 3 if they are missing (the list may have shifted)
#   -j     print the item as mdq JSON, sub-items included, instead of its text
#   -i     a fragment SECTION also matches explicit heading ids ({#id}, MyST (id)=, <a id>)
# Example: md-list-item.sh -w "memory" AGENTS.md "Memory persistence" 1
#          md-list-item.sh -w "memory" AGENTS.md '#memory-persistence' 1
# Exit:    0 found, 1 section or item not found, 2 usage error, 3 words not in item,
#          4 the fragment matches several headings (they are listed).
set -euo pipefail
list=1 words="" json=false ids=()
while getopts "l:w:ji" opt; do
    case $opt in
        l) list=$OPTARG ;;
        w) words=$OPTARG ;;
        j) json=true ;;
        i) ids=(-i) ;;
        *) exit 2 ;;
    esac
done
shift $((OPTIND - 1))
[ $# -eq 3 ] || { sed -n 's/^# \{0,1\}//; 4,12p' "$0" >&2; exit 2; }
file=$1 section=$2 ref=$3

path=$(printf '%s' "$ref" | tr -d '()' | sed 's/\.$//')
[[ $path =~ ^[1-9][0-9]*(\.[1-9][0-9]*)*$ ]] || { echo "bad REF: $ref" >&2; exit 2; }
[[ $list =~ ^[1-9][0-9]*$ ]] || { echo "bad LIST: $list" >&2; exit 2; }
positions="[${path//./,}]"

if [[ $section == \#* ]]; then
    # A fragment: md_section.py finds the section; mdq parses that text alone.
    rc=0; text=$("$(dirname "$0")/md_section.py" --raw "${ids[@]}" "$file$section") || rc=$?
    [ "$rc" -eq 0 ] || exit "$rc"
    sections=$(mdq -o json '# *' <<<"$text")
elif ! sections=$(mdq -o json "# \"${section//\"/\\\"}\"" "$file" 2>/dev/null); then
    echo "section not found: $section" >&2; exit 1
fi
count=$(jq '.items | length' <<<"$sections")
[ "$count" -gt 1 ] && [[ $section != \#* ]] && echo "warning: $count sections match \"$section\"; using the first" >&2

# Walk down: take item $n of the current list, then continue in that item's first sub-list.
if ! item=$(jq -ce --argjson p "$positions" --argjson l "$list" '
    def lists: map(select(has("list")) | .list);
    reduce $p[] as $n (
        {list: (.items[0].section.body | lists)[$l - 1]};
        (.list // [])[$n - 1].item as $i
        | {item: $i, list: (($i // []) | lists)[0]}
    ) | .item // empty' <<<"$sections"); then
    echo "item $ref not found in list $list of section \"$section\"" >&2; exit 1
fi

text=$(jq -r 'map(.paragraph // empty) | join("\n")' <<<"$item")
if [ -n "$words" ] && ! grep -qiF -- "$words" <<<"$text"; then
    echo "item $ref does not contain \"$words\": $text" >&2; exit 3
fi
if $json; then printf '%s\n' "$item"; else printf '%s\n' "$text"; fi
