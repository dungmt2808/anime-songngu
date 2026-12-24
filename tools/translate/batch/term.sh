#!/bin/bash
# term.sh JA...: how a Japanese word was translated in episodes 0001-0300
cd "$(dirname "$0")/../../../.translate-work" || exit 1
for w in "$@"; do echo "== $w"; grep -m2 -H -- "$w" Doraemon-0[0-2]*/lines.tsv Doraemon-0300/lines.tsv | head -${N:-4} | while IFS=$'\t' read -r a b c; do d=${a%%/*}; i=${a##*:}; printf '%s %s | %s || %s\n' "${d#Doraemon-}" "$i" "$c" "$(grep -P "^$i\t" $d/vi.tsv | cut -f2)"; done; done
