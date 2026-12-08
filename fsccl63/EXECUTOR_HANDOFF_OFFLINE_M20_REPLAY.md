# FSCCL-63 Executor Handoff — offline M20 v2 decision replay

## Purpose

This is a CPU-only forensic audit of the two already completed FSCCL-62 M20 v2 candidate runs. It replays the exact M20 v2 policy from the authorized runtime commit against the saved transitions61.jsonl and actions.jsonl files, one training step at a time.

It does **not** train a model, read CIFAR data, change any existing run, run SHUF, use a GPU, or alter H6_eff, M20, the selector, or any thresholds.

The audit separates the merged cross_state_transfer_rejected_target_evidence count into the actual decision bottlenecks:
- no eligible source-to-target relation edge;
- target node has too few stored samples;
- neutral action has too few nearby samples or insufficient effective sample size;
- transferred proposal has too few nearby samples or insufficient effective sample size;
- the target-local LCB does not beat the neutral LCB by the fixed margin;
- relation-map confidence is below its existing gate;
- successful transfer (expected count currently zero).

It also replays the complete action path: M20.act(state), the stateful Glia40 DoseBalancer.balance transform, the Glia40 layer clip/mean normalization, and the final Glia61 project_layer_scales projection. This matches the controller path that produces the 7D action recorded in Transition61. It then verifies that the replay reproduces each saved action. This is the critical validity check: decision-reason counts should not be interpreted unless action replay is exact within the declared tolerance and replayed hook counts match runtime_identity.json.

## Immutable run inputs

Authorized policy source: 4fd15df1497327250916d070883f77e030790ae1

Run root:
    /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl62/stage2_10ep_authoritative_fsccl62_m20_20261208

Candidate run IDs:

- Seed 0: R61-M20_s0_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s0
- Seed 1: R61-M20_s1_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s1

Each candidate must supply all three existing files:
- transitions61.jsonl
- actions.jsonl
- runtime_identity.json

The audit checks the five policy source files against the authorized commit and checks the runtime identity commit and act/observe counts. Do not regenerate or edit these input files.

## Execution

Use a clean clone of this branch (or an existing clean checkout at its exact HEAD). The only Python dependency beyond the repository source is NumPy, available in the project environment.

    git clone https://github.com/HUX3273/glial-bicyc.git \
      /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl63
    git -C /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl63 \
      checkout fsccl63-m20-runtime-replay-audit
    git -C /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl63 \
      status --porcelain

The final command must print nothing. Then run the following in the existing project environment:

    export REPO=/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl63
    export ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl62/stage2_10ep_authoritative_fsccl62_m20_20261208
    export PYTHON=/home/hxz/miniconda3/envs/jittor_env/bin/python
    export PYTHONPATH="$REPO/src:$REPO"

    mkdir -p "$ROOT/offline_audit"

    "$PYTHON" "$REPO/fsccl63/replay_m20_transfer_audit.py" \
      --repo "$REPO" --seed 0 \
      --transition-log "$ROOT/R61-M20_s0_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s0/transitions61.jsonl" \
      --actions-log "$ROOT/R61-M20_s0_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s0/actions.jsonl" \
      --runtime-identity "$ROOT/R61-M20_s0_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s0/runtime_identity.json" \
      --output "$ROOT/offline_audit/m20_seed0.json"

    "$PYTHON" "$REPO/fsccl63/replay_m20_transfer_audit.py" \
      --repo "$REPO" --seed 1 \
      --transition-log "$ROOT/R61-M20_s1_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s1/transitions61.jsonl" \
      --actions-log "$ROOT/R61-M20_s1_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s1/actions.jsonl" \
      --runtime-identity "$ROOT/R61-M20_s1_4fd15df14973_2f446b536a5e_fsccl62_m20_v2_s1/runtime_identity.json" \
      --output "$ROOT/offline_audit/m20_seed1.json"

The script refuses to overwrite an existing output. Use a new empty offline_audit directory for a fresh invocation. It defaults to the run configuration (lr=0.02, eps=0.35, action tolerance 1e-8).

## Required return

Return both JSON outputs and the complete console output. Report:
- decision_replay_consistent for each seed;
- 2230/2230 action matches and maximum absolute action difference;
- replayed versus recorded hook-count equality;
- decision_reason_counts;
- neutral_prediction_support_counts;
- candidate_prediction_support_counts;
- target-node sample count distribution;
- any accepted edges, which should agree with zero transfer-success hooks if empty.

If action replay is not exact, source-file hashes do not match, runtime commit is wrong, or hook counts disagree, stop. Do not interpret the rejection breakdown; return the failure outputs to Brain for audit.

## Authorization boundary

This handoff authorizes **only an offline CPU replay of the existing records**. It does not authorize training, a new 10ep pilot, 30ep, 200ep, parameter changes, or selector changes. No GPU should be allocated.
