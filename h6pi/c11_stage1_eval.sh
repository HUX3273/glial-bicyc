#!/bin/bash
# Wait for C10 Stage-1 driver to drain, then run Eq.27 canonical evaluation over
# the candidate runs and every 10ep B0 baseline needed for the paired verdict.
R=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6pi
S=$R/_logs/C11_S1_20261213/pipeline_status.json
for i in $(seq 1 240); do
  n=$(python3 -c "import json;d=json.load(open('$S'));print(len(d['pending'])+len(d['active']))" 2>/dev/null)
  if [ "$n" = "0" ]; then echo C10_S1_DRAINED; break; fi
  sleep 30
done
sleep 10
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-h6pi
/home/hxz/miniconda3/envs/jittor_env/bin/python h6pi/official_metrics.py \
  --scan $R/C11_S1_20261213 \
  --scan $R/BASE10FILL_20261213 \
  --scan $R/L1_20261212 \
  --scan $R/BASE10_20261212 \
  --out-csv $R/_logs/C11_STAGE1_EQ27.csv \
  > $R/_logs/C11_S1_20261213/eq27_eval.log 2>&1
echo EVAL_DONE rc=$?
cat $R/_logs/C11_S1_20261213/eq27_eval.log
