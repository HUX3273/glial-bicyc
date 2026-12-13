#!/bin/bash
# Phase driver: after the 10ep screen queues drain, run the remaining 10ep gap
# cells and then the 30ep stage (H6-REF, H6-KNORM, Official-B0) on P0 and P3.
# Waits for other queues; never touches GPU 0 (hardware fault) or GPU 1-3 (200ep control).
set -u
ROOT=/data/hxz/fsccl74_h6_autoresearch
RR10=$ROOT/runs/SCREEN10_20261213
RR30=$ROOT/runs/STAGE30_20261213
mkdir -p "$RR30" "$ROOT/runs/_logs"

# wait until no SCREEN10 queue is alive
while pgrep -f "queue.sh .*$RR10" > /dev/null 2>&1; do sleep 60; done
echo "[PHASE2 $(date -Is)] 10ep queues drained" >> "$ROOT/runs/_logs/phase2.log"

H6="fsccl74/run_h6_reset.py --arm H6-RESET --lossnorm off"
KN="fsccl74/run_h6_reset.py --arm H6-RESET --lossnorm off --apg-k-norm 1"
B0="fsccl74/run_b0_official.py --arm Official-B0"
HW="fsccl74/run_b0_official.py --arm B0-H6WEIGHT"

# ---------------- GPU 4 : 10ep gaps ----------------
"$ROOT/queue.sh" 4 "$RR10" \
  "$B0 --nepochs 10 --seed 2 --protocol P0 --tag B010P0" \
  "$H6 --nepochs 10 --seed 1 --protocol P3 --tag H6REF10P3" \
  "$KN --nepochs 10 --seed 1 --protocol P3 --tag KN10P3" \
  "$B0 --nepochs 10 --seed 1 --protocol P3 --tag B010P3" \
  "$HW --nepochs 10 --seed 1 --protocol P3 --tag H6W10P3" \
  "$HW --nepochs 10 --seed 0 --protocol P3 --tag H6W10P3" >> "$ROOT/runs/_logs/phase2.log" 2>&1 &

# ---------------- GPU 5 : 30ep P0 ----------------
"$ROOT/queue.sh" 5 "$RR30" \
  "$B0 --nepochs 30 --seed 0 --protocol P0 --tag B030P0" \
  "$B0 --nepochs 30 --seed 1 --protocol P0 --tag B030P0" \
  "$B0 --nepochs 30 --seed 2 --protocol P0 --tag B030P0" \
  "$H6 --nepochs 30 --seed 0 --protocol P0 --tag H6REF30P0" \
  "$H6 --nepochs 30 --seed 1 --protocol P0 --tag H6REF30P0" >> "$ROOT/runs/_logs/phase2.log" 2>&1 &

# ---------------- GPU 6 : 30ep P0 (cont) + P3 start ----------------
"$ROOT/queue.sh" 6 "$RR30" \
  "$H6 --nepochs 30 --seed 2 --protocol P0 --tag H6REF30P0" \
  "$KN --nepochs 30 --seed 0 --protocol P0 --tag KN30P0" \
  "$KN --nepochs 30 --seed 1 --protocol P0 --tag KN30P0" \
  "$KN --nepochs 30 --seed 2 --protocol P0 --tag KN30P0" >> "$ROOT/runs/_logs/phase2.log" 2>&1 &

# ---------------- GPU 7 : 30ep P3 ----------------
"$ROOT/queue.sh" 7 "$RR30" \
  "$B0 --nepochs 30 --seed 0 --protocol P3 --tag B030P3" \
  "$B0 --nepochs 30 --seed 1 --protocol P3 --tag B030P3" \
  "$B0 --nepochs 30 --seed 2 --protocol P3 --tag B030P3" \
  "$H6 --nepochs 30 --seed 0 --protocol P3 --tag H6REF30P3" \
  "$H6 --nepochs 30 --seed 1 --protocol P3 --tag H6REF30P3" \
  "$H6 --nepochs 30 --seed 2 --protocol P3 --tag H6REF30P3" >> "$ROOT/runs/_logs/phase2.log" 2>&1 &

echo "[PHASE2 $(date -Is)] launched gap + 30ep wave" >> "$ROOT/runs/_logs/phase2.log"
wait
echo "[PHASE2 $(date -Is)] all phase-2 queues finished" >> "$ROOT/runs/_logs/phase2.log"
