#!/bin/bash
# fix.sh EP "idx<TAB or space>text" ... : replace single lines, apply, log
B=$(cd "$(dirname "$0")" && pwd); W=$B/../../..; e=$1; n=$2; shift 2
if [ $# -gt 0 ]; then printf '%s\n' "$@" | python3.11 "$B/save.py" $e --part | head -1 | cut -c1-60; fi
echo "- ${e#0}: $n sheets, $# lines" >> $W/.translate-work/PROGRESS-frames.md
