# FSCCL-65 Executor Handoff — M07-R2 10ep Identification Pilot

Status: **PREPARED / NOT YET AUTHORIZED**. Do not execute until Brain explicitly releases the final tested commit SHA after CPU CI and code review.

## 1. Objective

Test whether revised M07 learns a state-conditioned functional consequence response from randomized, delayed-credit layer interventions, and whether the policy improves official continual-learning metrics beyond its exact action-multiset state-shuffled counterfactual.

This is one candidate, not a mechanism search. FSCCL remains the only mainline.

## 2. Exact scope

- Arm: `R61-M07` (revised contextual causal micro-intervention learner).
- Counterfactual: `R61-M07-SHUF`, built from each candidate's own `actions.jsonl`.
- Stage: **10ep only**.
- Seeds: **0 and 1 only** (the frozen 10ep aggregator requires these two seeds).
- Total: four runs.
- GPUs: candidate seeds 0/1 in parallel on GPUs 1/2; after both finish, paired SHUF seeds 0/1 in parallel on GPUs 1/2.
- H6_eff baseline: reuse the existing official baseline file; do not rerun H6_eff.

## 3. Preconditions

- Checkout must be the exact Brain-authorized SHA; clean worktree.
- Python: `/home/hxz/miniconda3/envs/jittor_env/bin/python`.
- Baseline:
  `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json`
- Mechanism config:
  `fsccl61/stage2/mechanisms/M07.json`
  It must attest `GLIA_FSCCL61_STATE_CONDITIONED=1`.
- New isolated root (must not already exist):
  `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_fsccl65_m07_r2_20261208`
- Set `LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:$LD_LIBRARY_PATH`.
- Pass `--aggregate-root "$ROOT"` to every run. This is mandatory to prevent older Stage 2 directories or historical M07 runs from contaminating aggregation.

## 4. Candidate runs (parallel)

From the clean repository root:

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_fsccl65_m07_r2_20261208
BASE=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
[ ! -e "$ROOT" ] || { echo "Refusing to reuse existing run root: $ROOT"; exit 74; }
mkdir -p "$ROOT"

"$PY" runners/run_t05_autoresearch.py --seed 0 --gpu 1 --nepochs 10 \
  --run-root "$ROOT" --aggregate-root "$ROOT" --arm R61-M07 \
  --mechanism-json fsccl61/stage2/mechanisms/M07.json \
  --stage 10ep --baseline "$BASE" --tag fsccl65_m07_r2_s0 \
  > "$ROOT/candidate_s0.log" 2>&1 &
P0=$!
"$PY" runners/run_t05_autoresearch.py --seed 1 --gpu 2 --nepochs 10 \
  --run-root "$ROOT" --aggregate-root "$ROOT" --arm R61-M07 \
  --mechanism-json fsccl61/stage2/mechanisms/M07.json \
  --stage 10ep --baseline "$BASE" --tag fsccl65_m07_r2_s1 \
  > "$ROOT/candidate_s1.log" 2>&1 &
P1=$!
wait "$P0"
wait "$P1"
```

Wait for both candidates to reach `COMPLETED`. Record each exact run directory, run ID, `actions.jsonl`, `transitions61.jsonl`, `runtime_identity.json`, `summary.json`, and source manifest. Verify both candidate identities have identical commit, config hash, mechanism-config hash, and source manifest hash.

## 5. Paired SHUF runs (parallel, only after candidate completion)

Use the exact candidate directory reported for each seed. Never reconstruct or approximate the source path.

```bash
CAND0=/absolute/path/to/the/completed/R61-M07_seed0_run
CAND1=/absolute/path/to/the/completed/R61-M07_seed1_run

"$PY" runners/run_t05_autoresearch.py --seed 0 --gpu 1 --nepochs 10 \
  --run-root "$ROOT" --aggregate-root "$ROOT" --arm R61-M07-SHUF \
  --mechanism-json fsccl61/stage2/mechanisms/M07.json \
  --shuffle-source "$CAND0/actions.jsonl" \
  --shuffle-source-run-id "$(basename "$CAND0")" \
  --stage 10ep --baseline "$BASE" --tag fsccl65_m07_r2_shuf_s0 \
  > "$ROOT/shuf_s0.log" 2>&1 &
P0=$!
"$PY" runners/run_t05_autoresearch.py --seed 1 --gpu 2 --nepochs 10 \
  --run-root "$ROOT" --aggregate-root "$ROOT" --arm R61-M07-SHUF \
  --mechanism-json fsccl61/stage2/mechanisms/M07.json \
  --shuffle-source "$CAND1/actions.jsonl" \
  --shuffle-source-run-id "$(basename "$CAND1")" \
  --stage 10ep --baseline "$BASE" --tag fsccl65_m07_r2_shuf_s1 \
  > "$ROOT/shuf_s1.log" 2>&1 &
P1=$!
wait "$P0"
wait "$P1"
```

## 6. Final aggregation (after all four runs complete)

The candidate runner's automatic aggregation may run before SHUF controls exist. Therefore, after both SHUF runs complete, explicitly run:

```bash
mkdir -p "$ROOT/aggregation"
"$PY" fsccl61/pipeline/aggregate61.py \
  --stage 10ep --arm R61-M07 --runs-root "$ROOT" \
  --baseline "$BASE" --out "$ROOT/aggregation/R61-M07.final.json"
```

Do not aggregate against the parent directory. The root must contain only these four authorized runs.

## 7. Required evidence

Return:
- exact authorized SHA, clean-tree proof, effective config and hashes;
- all four run IDs, return codes, run records, identity documents, manifests;
- official A_last/A_inc/Forget and all ten task-end metrics;
- candidate-vs-H6_eff and paired candidate-vs-SHUF per-seed/per-task deltas;
- selector JSON and exact reasons;
- action dose bank identity, shuffled sequence change, intervention fraction, mean L1 dose gap;
- per-seed intervention counts by layer contrast and sign, propensity distribution, realised dose distribution;
- lag-credit accounting: one initial warm-up, then each action credited by the next batch's outcome; 1-step queue must not be reset at task boundaries;
- model response estimates and calibration on a temporally held-out final segment;
- verify all scalar action dimensions remained exactly H6_eff neutral and layer scales remained mean-one.

## 8. Stop rules

- Any identity/config/hash mismatch, dirty checkout, missing log, invalid transition count, or nonzero return code: stop and preserve artifacts.
- Do not rerun failed runs in-place; use a new root and ask Brain.
- If exact SHUF dose bank/sequence checks fail, selector result is invalid; do not manually substitute a control.
- If selector Keep is empty, stop. No 30ep/200ep.
- If selector keeps M07, report to Brain and wait for a separate 30ep authorization. This handoff does not authorize expansion.
- No H6_eff, selector, threshold, metric, or baseline changes.

## 9. Authorization state

**NOT AUTHORIZED.** Brain must provide the final exact commit SHA and explicit release before Executor starts.
