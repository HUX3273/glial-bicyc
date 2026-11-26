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

launchq () {  # name gpu seed dmode dist between
      local name=$1 gpu=$2 seed=$3 dm=$4 di=$5 be=$6
      CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
        env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
        GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
        GLIA_ECAF=0 GLIA_ECAFR=0 GLIA_ECAFR2=1 \
        GLIA_ECAFR2_DMODE=$dm GLIA_ECAFR2_DIST=$di GLIA_ECAFR2_BETWEEN=$be \
        GLIA_ECAFR2_DIAG_PATH=$LOGS/ecafr2_diag/${name}.jsonl \
        setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed $seed \
        --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
      echo "[launch] $name gpu=$gpu seed=$seed dmode=$dm dist=$di between=$be"
    }

case "${1:-main}" in
  smoke)
    # t=0 (10 classes) then t=1 (90 classes): exercises build(), the per-batch
    # capture, both routers and the engram loss in 2 epochs per task.
    launch ecaf_smoke 5 1993 2 2 1 1 1
    ;;
  smoke_base)
    # Same 2-task smoke with ECAF-R OFF but the probe ON: gives the baseline value of
    # "transported old-class separability" so the ECAF-R number can be interpreted.
    mkdir -p $LOGS/ecafr_diag
    name=base_smoke
    CUDA_VISIBLE_DEVICES=6 BICYC_SRC=$R/BiCyc/src \
      env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
      GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off GLIA_ECAFR=0 \
      GLIA_ECAFR_PROBE=1 \
      setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 2 --num-tasks 2 --seed 1993 \
      --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
    echo "[launch] $name (baseline separability probe)"
    ;;
  smoke_r)
    # ECAF-R smoke: relational D/cycle + A-path support + coordinate fix.
    mkdir -p $LOGS/ecafr_diag
    name=ecafr_smoke
    CUDA_VISIBLE_DEVICES=5 BICYC_SRC=$R/BiCyc/src \
      env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
      GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
      GLIA_ECAF=0 GLIA_ECAFR=1 GLIA_ECAFR_DREL=1 GLIA_ECAFR_CREL=1 GLIA_ECAFR_AENG=1 \
      GLIA_ECAFR_DIAG_PATH=$LOGS/ecafr_diag/${name}.jsonl \
      setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 2 --num-tasks 2 --seed 1993 \
      --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
    echo "[launch] $name (2 task x 2 ep, ECAF-R complete)"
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
  ecafr)
    # Round 5: ECAF-R.  All arms share the D1 D-router (shared=0, floor_D=0.05) unless
    # the arm name ends in F, which additionally arms the round-4 Fisher operator.
    launchr () {  # name gpu seed fisher drel crel aeng
      local name=$1 gpu=$2 seed=$3 fis=$4 drel=$5 crel=$6 aeng=$7
      CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
        env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
        GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
        GLIA_ECAF=$fis GLIA_ECAFR=1 GLIA_ECAFR_DREL=$drel GLIA_ECAFR_CREL=$crel \
        GLIA_ECAFR_AENG=$aeng \
        GLIA_ECAFR_DIAG_PATH=$LOGS/ecafr_diag/${name}.jsonl \
        setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed $seed \
        --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
      echo "[launch] $name gpu=$gpu seed=$seed ecaf=$fis drel=$drel crel=$crel aeng=$aeng pid=$!"
    }
    mkdir -p $LOGS/ecafr_diag
    launchr ecafr_fix_30_s1993    0 1993 0 0 0 0   # coordinate fix only
    launchr ecafr_d_30_s1993      1 1993 0 1 1 0   # + relational D / old cycle
    launchr ecafr_a_30_s1993      2 1993 0 0 0 1   # + A-path engram support
    launchr ecafr_full_30_s1993   3 1993 0 1 1 1   # complete ECAF-R (D1 router)
    launchr ecafr_full_30_s1994   4 1994 0 1 1 1   # complete ECAF-R, 2nd seed
    launchr ecafr_fullF_30_s1993  5 1993 1 1 1 1   # complete ECAF-R on the Fisher router
    ;;
  ecafr2fix)
    # Two single-knob corrections implied by the measured loss scales:
    #  (a) additive relation: keep the D-path MSE, add the KL (w=1) instead of replacing;
    #  (b) support term down-weighted to 10% of the A-path MSE (measured ratio at
    #      convergence was 1.3x, i.e. the support term had become the main objective).
    launchr2 () {  # name gpu dadd aeng leng
      local name=$1 gpu=$2 dadd=$3 aeng=$4 leng=$5
      CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
        env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
        GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
        GLIA_ECAF=0 GLIA_ECAFR=1 GLIA_ECAFR_DREL=0 GLIA_ECAFR_CREL=0 \
        GLIA_ECAFR_DADD=$dadd GLIA_ECAFR_AENG=$aeng GLIA_ECAFR_LENG=$leng \
        GLIA_ECAFR_DIAG_PATH=$LOGS/ecafr_diag/${name}.jsonl \
        setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed 1993 \
        --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
      echo "[launch] $name gpu=$gpu dadd=$dadd aeng=$aeng leng=$leng"
    }
    mkdir -p $LOGS/ecafr_diag
    launchr2 ecafr_dadd_30_s1993   6 1 0 0.5    # (a) MSE + KL, no A support
    launchr2 ecafr_loweng_30_s1993 7 0 1 0.05   # (b) support at 1/10 weight
    ;;
  r2)
    # Round 6: ECAF-R2 = frozen-D input Jacobian (fixed) + Gaussian W2 distribution
    # transport on the A path, D keeps coordinate MSE (+ optional relation).
    mkdir -p $LOGS/ecafr2_diag
    launchq ecafr2_d_30_s1993     0 1993 add 0 0
    launchq ecafr2_a_30_s1993     1 1993 mse 1 1
    launchq ecafr2_full_30_s1993  2 1993 add 1 1
    launchq ecafr2_full_30_s1994  6 1994 add 1 1
    ;;
  r2seed2)
    launchq ecafr2_full_30_s1994  6 1994 add 1 1
    ;;
  probe)
    # Round-6 decomposition: same 30ep protocol, transport audits ON, baseline vs R2-A.
    # Answers "why did preserving the class-conditional distribution hurt retention".
    probeb () {  # name gpu ecafr2
      local name=$1 gpu=$2 q=$3
      CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
        env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
        GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
        GLIA_ECAF=0 GLIA_ECAFR=0 GLIA_ECAFR2=$q \
        GLIA_ECAFR2_DMODE=mse GLIA_ECAFR2_DIST=$q GLIA_ECAFR2_BETWEEN=$q \
        GLIA_ECAFR_PROBE=1 \
        GLIA_ECAFR2_DIAG_PATH=$LOGS/ecafr2_diag/${name}.jsonl \
        setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed 1993 \
        --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
      echo "[launch] $name gpu=$gpu ecafr2=$q (probe on)"
    }
    mkdir -p $LOGS/ecafr2_diag
    probeb probe_base_30_s1993 0 0
    probeb probe_r2a_30_s1993  1 1
    probeb probe_r2b_30_s1993  0 1   # same recipe as r2a, gradient balance now armed
    ;;
  smoke_r2)
    mkdir -p $LOGS/ecafr2_diag
    name=ecafr2_smoke
    CUDA_VISIBLE_DEVICES=6 BICYC_SRC=$R/BiCyc/src \
      env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
      GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
      GLIA_ECAF=0 GLIA_ECAFR=0 GLIA_ECAFR2=1 GLIA_ECAFR2_DMODE=add \
      GLIA_ECAFR2_DIST=1 GLIA_ECAFR2_BETWEEN=1 \
      GLIA_ECAFR2_DIAG_PATH=$LOGS/ecafr2_diag/${name}.jsonl \
      setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 2 --num-tasks 2 --seed 1993 \
      --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
    echo "[launch] $name (2 task x 2 ep, ECAF-R2)"
    ;;
  r3)
    # Round 7: ECAF-R3.  The covs_raw transport fix is now unconditional for every arm,
    # so even the reference has to be re-run for comparability.
    launch3 () {  # name gpu seed master pair cap dadd
      local name=$1 gpu=$2 seed=$3 ms=$4 pr=$5 cp=$6 dd=$7
      CUDA_VISIBLE_DEVICES=$gpu BICYC_SRC=$R/BiCyc/src \
        env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
        GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
        GLIA_ECAF=0 GLIA_ECAFR=0 GLIA_ECAFR2=0 GLIA_ECAFR3=$ms \
        GLIA_ECAFR3_PAIR=$pr GLIA_ECAFR3_CAP=$cp GLIA_ECAFR3_DADD=$dd \
        GLIA_ECAFR3_DIAG_PATH=$LOGS/ecafr3_diag/${name}.jsonl \
        setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 30 --num-tasks 10 --seed $seed \
        --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
      echo "[launch] $name gpu=$gpu seed=$seed r3=$ms pair=$pr cap=$cp dadd=$dd"
    }
    mkdir -p $LOGS/ecafr3_diag
    case "${2:-w1}" in
      w1) launch3 r3_base_30_s1993 0 1993 0 0 0 0
          launch3 r3_pair_30_s1993 1 1993 1 1 0 0
          launch3 r3_cap_30_s1993  2 1993 1 1 1 0
          launch3 r3_full_30_s1993 7 1993 1 1 1 1 ;;
      w2) launch3 r3_base_30_s1994 0 1994 0 0 0 0
          launch3 r3_pair_30_s1994 1 1994 1 1 0 0
          launch3 r3_cap_30_s1994  2 1994 1 1 1 0
          launch3 r3_full_30_s1994 7 1994 1 1 1 1 ;;
      w3) ;;
    esac
    ;;
  smoke_r3)
    mkdir -p $LOGS/ecafr3_diag
    name=r3_smoke
    CUDA_VISIBLE_DEVICES=0 BICYC_SRC=$R/BiCyc/src \
      env GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05 GLIA_LAMBDA_BI=1 \
      GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=0 GLIA_GLIAL=off \
      GLIA_ECAF=0 GLIA_ECAFR=0 GLIA_ECAFR2=0 GLIA_ECAFR3=1 \
      GLIA_ECAFR3_PAIR=1 GLIA_ECAFR3_CAP=1 GLIA_ECAFR3_DADD=1 \
      GLIA_ECAFR3_DIAG_PATH=$LOGS/ecafr3_diag/${name}.jsonl \
      setsid $PY $R/run_lebt_plugin.py $COMMON --nepochs 2 --num-tasks 2 --seed 1993 \
      --exp-name $name --results-path $OUT/ > $LOGS/$name.log 2>&1 < /dev/null &
    echo "[launch] $name (2 task x 2 ep, ECAF-R3 complete)"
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
    echo "usage: $0 {smoke|smoke_r|smoke_base|smoke_r2|smoke_r3|probe|main|main2|alpha|ecafr|ecafr2fix|r2|r2seed2|r3|main200|status}"; exit 2;;
esac
