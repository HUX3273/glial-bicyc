#!/bin/bash
# Wait for C9 Part B driver to drain, then run Eq.27 canonical evaluation over
# every 10ep run needed for the C9 Stage-1 verdict (candidate + paired baselines).
R=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6pi
S=$R/_logs/C9_S1B_20261213/pipeline_status.json
for i in $(seq 1 240); do
  n=$(python3 -c "import json;d=json.load(open('$S'));print(len(d['pending'])+len(d['active']))" 2>/dev/null)
  if [ "$n" = "0" ]; then echo C9_S1B_DRAINED; break; fi
  sleep 30
done
sleep 10
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-h6pi
/home/hxz/miniconda3/envs/jittor_env/bin/python h6pi/official_metrics.py \
  --scan $R/C9_S1A_20261213 \
  --scan $R/C9_S1B_20261213 \
  --scan $R/BASE10FILL_20261213 \
  --scan $R/L1_20261212 \
  --scan $R/BASE10_20261212 \
  --out-csv /data/hxz/official_repro/BiCyc_official30_v1/runs_h6pi/_logs/C9_STAGE1_EQ27.csv \
  > $R/_logs/C9_S1B_20261213/eq27_eval.log 2>&1
echo EVAL_DONE rc=$?
cat $R/_logs/C9_S1B_20261213/eq27_eval.log
