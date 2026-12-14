#!/bin/bash
# One polling cycle executed ON the server, called by the agent-side watcher.
# Refreshes the registry, updates the status file, and prints the event count plus the tail
# so the caller can detect a new completion without a second round trip.
set -u
ROOT=/data/hxz/fsccl74_h6_autoresearch
G0=$ROOT/gate0_canonical_20261213
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
cd "$G0" || exit 1
"$PY" build_registry.py --out "$G0/registry.csv" --split >/dev/null 2>&1
"$PY" watchdog.py >/dev/null 2>&1
EV=$ROOT/analysis/watchdog_events.log
touch "$EV"
TAB=$(printf '\t')
echo "EVENTS=$(wc -l < "$EV")"
echo "DONE=$(grep -c "${TAB}COMPLETED${TAB}" "$EV" 2>/dev/null || echo 0)"
echo "STATUS_MD=$ROOT/analysis/watchdog_status.md"
echo "---TAIL---"
grep "${TAB}COMPLETED${TAB}" "$EV" 2>/dev/null | tail -n 8
echo "---ACTIVE---"
sed -n '/## Active/,/## Most recent/p' "$ROOT/analysis/watchdog_status.md" | sed '1,3d;/## Most recent/d' | head -14
