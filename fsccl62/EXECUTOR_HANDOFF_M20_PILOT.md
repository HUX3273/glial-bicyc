# FSCCL-62 Executor Handoff — M20-only 10ep paired pilot

This file is an execution recipe, not an authorization. Do not run until Brain's final message explicitly supplies the reviewed commit SHA and sets the pilot to AUTHORIZED.

## Scope

Exactly four GPU runs:
- R61-M20 candidate, seed 0 and seed 1.
- R61-M20-SHUF paired to each candidate's exact applied 7D action log.
- 10 epochs per task only.
- No other M01-M19 mechanisms; no 30ep or 200ep.

The script runs candidate seeds in parallel, then runs the two corresponding SHUF controls in parallel. It invokes the unchanged official 10ep aggregator and preserves a Keep=[] result as a valid outcome.

## Required environment

Use a clean clone at the exact commit SHA provided by Brain. Use a brand-new run root. The script defaults to GPU 1 and GPU 3; Executor may change those two GPU assignments after checking live availability, but must use distinct GPUs.

    export FSCCL62_M20_AUTHORIZED=1
    export FSCCL62_M20_COMMIT="<EXACT_SHA_FROM_BRAIN_RELEASE>"
    export FSCCL62_M20_REPO="/path/to/clean/glial-bicyc"
    export FSCCL62_M20_RUN_ROOT="/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl62/stage2_10ep_authoritative_fsccl62_m20_<unique_suffix>"
    export FSCCL62_M20_BASELINE="/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json"
    export FSCCL62_M20_PYTHON="/home/hxz/miniconda3/envs/jittor_env/bin/python"
    export FSCCL62_M20_GPU_SEED0=1
    export FSCCL62_M20_GPU_SEED1=3

    bash "$FSCCL62_M20_REPO/fsccl62/run_m20_pilot.sh"

The launcher verifies authorization, exact SHA, clean worktree, baseline, fresh run root, and distinct GPUs. It aborts if candidate evidence is incomplete or any candidate fails. The paired SHUF reads the candidate's actual actions.jsonl; it does not synthesize or rebalance a dose bank.

## Evidence to return to Brain

- Complete run root, including logs and four run directories.
- R61-M20 aggregation JSON and selector output.
- Both candidate/SHUF pairs' bank_multiset_match, sequence_changed, intervention_fraction_gap, mean_step_l1_gap, identity and state_conditioned fields.
- Per-seed A_last, A_inc, Forget and all ten final task accuracies versus H6_eff.
- Git commit SHA and run manifest.

Do not repair failures by changing thresholds, action banks, mechanism config, or selector. Stop and report any incomplete run.
