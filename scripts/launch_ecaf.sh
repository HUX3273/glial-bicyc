#!/bin/bash
# ECAF (Engram-Conditioned Astrocytic Fisher Capture) launcher.
#
#   bash scripts/launch_ecaf.sh smoke     # 2 tasks x 2 epochs, one GPU, must finish <10 min
#   bash scripts/launch_ecaf.sh main      # 6 arms x 30ep, one GPU each, ~40 min
#   bash scripts/launch_ecaf.sh status    # tail every log + report finished runs
#
# Base configuration is the post-fix D1 row (shared=0, floor_D=0.05), i.e. the best
# known D-router setting from round 3, so every ECAF arm differs from a measured run
# by the ECAF switches only.
set -u

R=/data/hxz/official_repro
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
# the conda env ships its own libstdc++; without this PIL fails with GLIBCXX_3.4.29
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
OUT=$R/BiCyc/results_ecaf
LOGS=$R/astro_logs
mkdir -p "$OUT" "$LOGS/ecaf_diag"

COMMON="--approach bicyc_lebt --datasets cifar100_icarl --nc-first-task 10 \
--batch-size 256 --criterion ce --classifier bayes --S 64 --lamb 1 \
--lr 0.1 --weight-decay 5e-4 --normalize --rotation --distillation projected_bi \
--lambda-bi 1 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 --use-test-as-val"

BASE_ENV="GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off GLIA_ECAF=1"

launch () {  # name gpu seed nepochs ntask fisher capture engram
  local name=$1 gpu=$2 seed=$3 ep=$4 nt=$5 fis=$6 cap=$7 eng=$8
  CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
    env $BASE_ENV GLIA_ECAF_FISHER=$fis GLIA_ECAF_CAPTURE=$cap GLIA_ECAF_ENGRAM=$eng \
    GLIA_ECAF_DIAG_PATH=$LOGS/ecaf_diag/${name}.jsonl \
    setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs $ep --num-tasks $nt --seed $seed \
    --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
  echo "[launch] $name gpu=$gpu seed=$seed ep=$ep nt=$nt fisher=$fis capture=$cap engram=$eng pid=$!"
}

case "${1:-main}" in
  smoke)
    # t=0 (10 classes) then t=1 (90 classes): exercises build(), the per-batch
    # capture, both routers and the engram loss in 2 epochs per task.
    launch ecaf_smoke 5 1993 2 2 1 1 1
    ;;
  main)
    # Component decomposition at seed 1993 + the full prototype at a second seed.
    # Every arm is the post-fix D1 base (shared=0, floor_D=0.05) plus ECAF switches.
    launch ecaf_f_30_s1993    0 1993 30 10 1 0 0   # Fisher D operator only
    launch ecaf_fc_30_s1993   1 1993 30 10 1 1 0   # + class capture
    launch ecaf_fe_30_s1993   2 1993 30 10 1 0 1   # + engram geometry
    launch ecaf_c_30_s1993    3 1993 30 10 0 1 0   # capture on the cov-mode base
    launch ecaf_sham_30_s1993 4 1993 30 10 2 0 0   # dose-matched variance control
    launch ecaf_full_30_s1993 5 1993 30 10 1 1 1   # complete ECAF
    launch ecaf_full_30_s1994 6 1994 30 10 1 1 1   # complete ECAF, second seed
    ;;
  main2)
    # Second seed for the two arms that carry the structural claim
    # (Fisher selection vs dose-matched variance selection).
    launch ecaf_sham_30_s1994 0 1994 30 10 2 0 0
    launch ecaf_f_30_s1994    1 1994 30 10 1 0 0
    ;;
  alpha)
    # Single diagnostic arm: the bounded EMA (alpha = 1-rho_a) cannot integrate a
    # ~50-batch event window at tau_a = 100 batches, so the capture state stays ~0.006
    # and the operator gains ~0.02 in trace. Here alpha = 1 makes a_c an unbounded
    # accumulator whose profile is normalised to max 1, i.e. "what if capture were
    # allowed to saturate". One arm, not a dose sweep.
    name=ecaf_fullA_30_s1993
    CUDA_VISIBLE_DEVICES=7 BICYC_SRC=$R/BiCyc/src \
      env $BASE_ENV GLIA_ECAF_FISHER=1 GLIA_ECAF_CAPTURE=1 GLIA_ECAF_ENGRAM=1 \
      GLIA_ECAF_ALPHA=1.0 \
      GLIA_ECAF_DIAG_PATH=$LOGS/ecaf_diag/${name}.jsonl \
      setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed 1993 \
      --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
    echo "[launch] $name gpu=7 alpha=1.0 (saturating capture diagnostic)"
    ;;
  main200)
    # Round-5 first move (HANDOFF §3.1): the 30ep screen penalises a stability-biased
    # mechanism, because the plugin's round-3 failure was OVER-plasticity at 200ep.
    launch ecaf_full_200_s1993 0 1993 200 10 1 1 1
    launch ecaf_full_200_s1994 1 1994 200 10 1 1 1
    ;;
  status)
    for f in $LOGS/ecaf_*.log; do
      [ -e "$f" ] || continue
      printf "%-28s %s  %s\n" "$(basename $f)" "$(stat -c %y "$f" | cut -c1-16)" \
        "$(grep -c 'Test on task' "$f" 2>/dev/null) evals  $(tail -1 "$f" | cut -c1-60)"
    done
    ;;
  *)
    echo "usage: $0 {smoke|main|main2|alpha|main200|status}"; exit 2;;
esac
