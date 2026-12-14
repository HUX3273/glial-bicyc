#!/bin/bash
# Keep the experiment registry current and log every newly finished run.
#
# The registry is rebuilt from the run directories themselves, so nothing depends on an
# agent remembering to record something. Any run that reaches COMPLETED appears in
# registry.csv within one interval, and a one-line entry is appended to newly_completed.log
# the first time it is seen - that file is the append-only record used to fold results into
# the round documents.
set -u
ROOT=/data/hxz/fsccl74_h6_autoresearch
G0=$ROOT/gate0_canonical_20261213
LOG=$ROOT/analysis/registry_watch.log
NEW=$ROOT/analysis/newly_completed.log
mkdir -p "$ROOT/analysis"
touch "$NEW"

export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python

echo "[$(date +%H:%M:%S)] registry watcher start" >> "$LOG"
while true; do
  cd "$G0" || exit 1
  "$PY" build_registry.py --out "$G0/registry.csv" --split >> "$LOG" 2>&1
  # report rows that are complete now and were not seen complete before
  "$PY" - "$G0/registry.csv" "$NEW" <<'PYEOF'
import csv, os, sys
reg, seen = sys.argv[1], sys.argv[2]
done = set()
if os.path.exists(seen):
    for line in open(seen):
        parts = line.rstrip("\n").split("\t")
        if parts:
            done.add(parts[0])
new = []
for r in csv.DictReader(open(reg, encoding="utf-8")):
    if r["status"] != "COMPLETED" or not r["A_last"]:
        continue
    key = r["experiment_id"]
    if key in done:
        continue
    new.append(r)
    with open(seen, "a") as fh:
        fh.write("\t".join([key, r["arm_class"], r["protocol"], str(r["budget_ep"]),
                            str(r["seed"]), r["A_last"], r["A_inc"], r["F_last"],
                            r["candidate_knobs"]]) + "\n")
if new:
    for r in new:
        print("NEW_COMPLETED %s %s %sep s%s  %s/%s/%s  %s"
              % (r["arm_class"], r["protocol"], r["budget_ep"], r["seed"],
                 r["A_last"], r["A_inc"], r["F_last"], r["candidate_knobs"]))
PYEOF
  sleep 300
done
