# Executor taskbook — H6-Generalization / H6-TCR v1

**Authorization:** run one targeted paired 30ep validation matrix for H6-TCR only, after the focused unit tests pass. This is not the autoresearch loop and does not close the full paper-protocol audit. Do not launch any 200ep runs or broad cross-dataset autoresearch.

## 1. Source and branch

The curated ZIP is a self-contained executor root and includes a minimal clean Git repository. Unzip it and run all commands from the extracted `H6-Generalization-Executor-v1/` directory. Its local snapshot commit differs from the upstream commit; `BUNDLE_MANIFEST.json` and `UPSTREAM_COMMIT.txt` record the exact upstream source revision and per-file hashes.

- Repository: `HUX3273/glial-bicyc`
- Branch: `h6-generalization-v1`
- Current implementation file: `src/approach/bicyc_lebt_apg.py`
- Unit tests: `tests/test_h6_task_conditioned_projection.py`
- Candidate profile: `H6_GENERALIZATION/profiles/h6_tcr_v1.json`
- Frozen H6 code/profile identities are recorded in `EXPERIMENT_LEDGER.md`.
- Full BiCyc paper protocol inventory and metric definitions: `PAPER_PROTOCOL_LOCK.md`.
- Machine-readable eight-cell protocol manifest: `bi_cyc_paper_protocols_v1.json`.

The candidate is an opt-in modification to H6's existing APG old-class projection. Do not add any other mechanism, loss, controller, or hyperparameter change.

## 2. First run: unit tests and identity check

In the pinned `jittor_env` / project environment, run:

```bash
python -m py_compile src/approach/bicyc_lebt_apg.py src/approach/bicyc_h6_phase20.py FSCCL76/run_protocol.py
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_task_conditioned_projection.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_glia61_infra.py' -v
```

Keep this preflight focused; do not run the unrelated historical mechanism suites. Verify:
- T10 equal-size projection matches the legacy formula within tolerance;
- T20 five-class grouping produces one basis per true task and rank ≤4;
- unequal task sizes preserve rank-weighted projection budget;
- malformed task offsets fail closed;
- H6 default profile (`GLIA_APG_TASK_PROJ=0`) is unchanged;
- candidate probe restores Python/NumPy/Torch/CUDA/DataLoader RNG states and model mode.

If tests fail, do not train; send the failure and traceback to Brain.

Then run a non-training identity preflight for P0–P3 using a separate preflight root and tag. This checks the candidate profile, source tree, data hashes and protocol manifests without consuming a training run ID:

```bash
PREFLIGHT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tcr_v1_preflight
for P in P0 P1 P2 P3; do
  GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
  python FSCCL76/run_protocol.py --protocol "$P" --method H6-TCR --candidate-profile H6_GENERALIZATION/profiles/h6_tcr_v1.json --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$PREFLIGHT" --tag H6-TCR-v1-preflight --dry-run || exit 1
done
```

If any preflight fails, do not launch training.

## 3. Candidate environment

Start from the exact H6 effective profile. Add only:

```bash
GLIA_H6_TCR=1
GLIA_APG_TASK_PROJ=1
GLIA_APG_TASK_K=8
GLIA_APG_TASK_TEMP=0.1
GLIA_APG_TASK_MIX=0.5
GLIA_APG_TASK_BASE=0.75
```

For P3, first apply the frozen `H6-EFF-PHASE20` profile (LEBT start 10, APG start 12), then add the six candidate values. Do not use P3 T10 profile or recalculate any other setting.

## 4. Paired validation matrix (12 candidate runs)

Use the extended `FSCCL76/run_protocol.py --method H6-TCR` runner. It preserves the existing B0/H6 branches and adds a separately hashed candidate profile with runtime task-projection diagnostics. Run seed 0 on all four protocols first; if each run reaches task 2 with a valid projector and the final runtime audit passes, immediately run seeds 1 and 2. This is a runtime-integrity check only: do not stop or continue based on seed-0 performance.

Run H6-TCR-v1 for seeds 0, 1, 2 on each existing 30ep protocol:

| Protocol | Task stream | Budget | Reuse controls |
|---|---|---:|---|
| P0 | CIFAR-100 canonical T10 | 30ep/task | Reuse existing P0 B0/H6 Stage2 controls |
| P1 | CIFAR-100 permutation A, T10 | 30ep/task | Reuse the archived Stage2 base B0/H6 controls (R0 audit; R1 hardening pending) |
| P2 | CIFAR-100 permutation B, T10 | 30ep/task | Reuse Stage2R-R1 B0/H6 controls |
| P3 | CIFAR-100 canonical T20 (20×5) | 30ep/task | Reuse Stage2R-R1 B0/H6 controls |

Total: 4 protocols × 3 seeds = 12 candidate runs. Do not rerun B0 or H6 controls. The raw `acc_tag`, per-task matrices, source identities, and base audit report are archived. Reuse them; do not rerun controls. Brain's review found that the original Stage2R audit snapshot omitted some files read by the script and had fail-open branches for missing H6 args. Stage2R-R1 offline hardening remains pending. Treat these metrics as archived historical controls, not as proof that the R0 snapshot audit was complete. The candidate runner independently rechecks its own source/data/protocol identity.

Run root must be new and unique: `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tcr_v1_20261210`. Run from the repository root. First launch the four seed-0 runs in parallel:

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tcr_v1_20261210
pids=()
python FSCCL76/run_protocol.py --protocol P0 --method H6-TCR --candidate-profile H6_GENERALIZATION/profiles/h6_tcr_v1.json --seed 0 --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TCR-v1 & pids+=("$!")
python FSCCL76/run_protocol.py --protocol P1 --method H6-TCR --candidate-profile H6_GENERALIZATION/profiles/h6_tcr_v1.json --seed 0 --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TCR-v1 & pids+=("$!")
python FSCCL76/run_protocol.py --protocol P2 --method H6-TCR --candidate-profile H6_GENERALIZATION/profiles/h6_tcr_v1.json --seed 0 --gpu 4 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TCR-v1 & pids+=("$!")
python FSCCL76/run_protocol.py --protocol P3 --method H6-TCR --candidate-profile H6_GENERALIZATION/profiles/h6_tcr_v1.json --seed 0 --gpu 5 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TCR-v1 & pids+=("$!")
status=0
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
exit "$status"
```

After all four seed-0 runs pass runtime integrity (not based on accuracy), run seeds 1 and 2 with the same protocol/GPU mapping, changing only `--seed`. Use GPUs 1,3,4,5,6,7 only; GPU 0 and 2 remain excluded by FSCCL-76. Use the runner's protocol JSONs and exact class-order hashes; do not manually recreate class orders.

## 5. Required outputs

For every run, preserve:
- exact command and full effective environment;
- commit SHA and clean/dirty state;
- protocol ID, class-order SHA, T, classes/task, epochs/task, batch size, seed;
- `summary.json`, `acc_tag`, per-task best/final/forget matrix;
- task-projection diagnostics (per-task class bounds, basis rank, similarity risk, allocated lambda);
- runtime and return code.

Aggregate candidate vs H6 and B0 for all three metrics. Primary forgetting comparison must match the BiCyc paper's class-weighted F_last: use F10 for all T10 protocols and F20 for T20. Also report F9/F19 old-task-only values for continuity with Stage2R-R1. Do not rank candidates using F_old while comparing against paper F_last.

Also report task0, task1, and per-task deltas. Task-level metrics are diagnostic, not an additional gate.

## 6. Decision rule (one useful readout, not a gate maze)

- Report paired-seed means and per-seed directions for (A_{last}), (A_{inc}), and Forget. Do not use seed 0 as a performance gate.
- If H6-TCR improves Forget in P1/P2/P3 and keeps (A_{last})/(A_{inc}) at least competitive with H6, continue with one targeted adjustment of the existing APG projection strength/mix; do not discard the direction for a trade-off.
- If it improves all three metrics over H6 on the CIFAR protocol matrix, advance the same H6-internal mapping to the remaining BiCyc paper protocols.
- If the result is mixed or neutral, use the per-task risk/basis diagnostics to make one targeted H6 adjustment and run the next paired iteration. Do not switch mechanism families or add a gate maze.
- **Final research target:** on every supported protocol, H6-Generalized must improve (A_{last}) and (A_{inc}), reduce Forget versus H6, and also remain better than official BiCyc. This first 30ep matrix cannot establish that final claim.
- Do not interpret a 30ep result as a 200ep result.

## 7. Hard boundaries

- No 200ep training.
- No new datasets/protocols in this run.
- No H6 baseline changes.
- No official BiCyc source changes.
- No ECAF/ECAFR/IUSM/FSCCL controller additions.
- No repeated runs to replace unfavorable seeds.
- No post-hoc parameter tuning in this matrix.

Send Brain the complete result bundle and the candidate commit identity for the next decision.
