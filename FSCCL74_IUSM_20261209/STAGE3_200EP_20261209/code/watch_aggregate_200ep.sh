#!/bin/bash
set -u
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep
OUT=/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_200ep_20261209
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
LOG="$ROOT/logs/watch_aggregate_200ep.log"
exec >>"$LOG" 2>&1
echo "[watch] start $(date -Is)"
for i in $(seq 1 720); do
  count=$(find "$ROOT" -mindepth 2 -maxdepth 2 -name summary.json 2>/dev/null | wc -l)
  echo "[watch] $(date -Is) completed_summaries=$count"
  if [ "$count" -ge 6 ]; then
    break
  fi
  sleep 60
done
count=$(find "$ROOT" -mindepth 2 -maxdepth 2 -name summary.json 2>/dev/null | wc -l)
if [ "$count" -lt 6 ]; then
  echo "[watch] timeout with only $count summaries"
  exit 2
fi
"$PY" "$OUT/aggregate_iusm_200ep.py" \
  --run-root "$ROOT" \
  --out "$OUT" \
  --official-baseline /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json \
  --historical-h6-root /data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch \
  --stage 200ep
rc=$?
echo "[watch] aggregate rc=$rc $(date -Is)"
if [ "$rc" -eq 0 ]; then
  "$PY" "$OUT/render_200ep_report.py" "$OUT"
  echo "[watch] render rc=$? $(date -Is)"
  touch "$OUT/AGGREGATED"
fi
exit "$rc"
