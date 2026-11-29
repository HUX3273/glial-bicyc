# BT-APG R1-S Screening Protocol

**Stage:** R1-S (30 epochs/task, 5 arms × 2 paired seeds = 10 runs)  
**Status:** complete (2026-11-29): 10/10 runs finished, 55/55 test points each. Results and Gate decision are in `research/BTAPG_R1S_REPORT.md`.  
**Parent protocol:** `research/BTAPG_R1_PROTOCOL.md` (R1.1).

## 0. What R1-S is and is not

R1-S is a low-cost screening stage, not a performance proof and not a predictor of the 200-epoch result. It answers three questions:

1. Does APG actually change BiCyC's learning trajectory, rather than merely being present in the code?
2. Is B2's split routing (CE/AC routed, D-path correction unmodified) better for the stability–plasticity balance than B1's all-gradient routing?
3. Is any observed benefit associated with a meaningful geometric direction, rather than a generic change in gradient dose?

It does **not** prove BT-APG is effective, does **not** predict R1-F scores, and does **not** justify closing the APG line if all five arms are similar. A null/ambiguous screen triggers state-evolution analysis first.

## 1. Matrix

| Arm | Configuration | Question |
|---|---|---|
| B0 | official `--approach bicyc` | current real baseline on this server track |
| B1 | `bicyc_apg --apg-mode all` | does modulating all backbone representation gradients help? |
| B2 | `bicyc_apg --apg-mode plastic` | is keeping the D-path correction signal better? (primary candidate) |
| B3 | `bicyc_apg --apg-mode shuffled` | does geometric direction matter? |
| B4 | `bicyc_apg --apg-mode isotropic` | is it only a gradient-dose effect? |

- Seeds: **1993, 1994**, paired across all five arms.
- Runs: **10**.
- Epochs: **30/task**, 10 tasks.
- All arms run on the **same server crop+flip track** and the same staged data. B0 is not a local upstream-augmentation baseline.
- If the trend is clear after two seeds, decide whether to add seed 1995; do not add it automatically.

## 2. Time scale: a separate 30-epoch calibration

The 30-epoch screen is not `nepochs=200` truncated. BiCyC-CIFAR100-10×10 has 5,000 samples/task. With batch 256 and the official `drop_last=True` loader:

\[
H_{\text{task}}=\left\lfloor\frac{5000}{256}\right\rfloor \times E = 19E.
\]

For `E=30`, `H=570`; for `E=200`, `H=3,800`. The implementation recomputes `rho/alpha` from the actual loader length and preserves the R059 steady-state gain:

\[
\rho=\exp(-1/H),\qquad
\alpha=\alpha_{\text{ref}}\frac{1-\rho}{1-\rho_{\text{ref}}},\qquad
\alpha/(1-\rho)=500.
\]

Resolved values:

| Stage | Epochs | Updates/task | rho | alpha |
|---|---:|---:|---:|---:|
| R1-S | 30 | 570 | `0.9982471520705772` | `0.8764239647113814` |
| R1-F | 200 | 3,800 | `0.9997368767282647` | `0.13156163586763858` |

`beta=10.0`, `refresh=10`, `free_gain=0.5`, `top_k=43` for 64-D. These are fixed, not scanned.

Task 0's rotation wrapper expands task-0 updates by roughly 4×; calibration uses the standard un-rotated task length. K is only accumulated during task 0 (APG is not applied at task 0), so this only makes warm-up reach steady state sooner.

**Isolation rule:** R1-S and R1-F diagnostics/results must be stored under separate roots (`results/BTAPG_R1S` vs `results/BTAPG_R1`), must carry `stage=R1S|R1F` and `nepochs`, and must never be merged into one performance table. A 30-epoch number cannot be labelled as a 200-epoch result.

## 3. Code and data protocol

### 3.1 Official code hashes

| File | md5 | Status |
|---|---|---|
| `src/approach/bicyc.py` | `354a3180412069941b483826cae3a0dc` | PASS |
| `src/main_incremental.py` | `002b273c3a9e917b221bf5a8ae6f2421` | PASS |
| `src/datasets/data_loader.py` (server) | `202461662ddb0a003b41922ebf7594f1` | PASS, crop+flip |
| `src/utils.py` | `452bbeea9818253888f336e4b5cfbdc2` | PASS |
| `src/approach/models/resnet18.py` | `63743c728ce58d5ec52e69e0119c340b` | `OBSERVED_ONLY`, accepted below |

`resnet18.py` is not in the original `BASELINE_CODE_LOCK.md`. For R1-S it is **explicitly accepted as an observed-only item**: it is unchanged from the official tree, all five arms use the same file, and preflight records its hash. This is a recorded protocol revision, not a claim that the old lock certified it. See `BASELINE_CODE_LOCK.md` §1.6.

### 3.2 Data-root shim

The server `/data/cifar100` contains a non-standard pickle whose train/test keys are `labels`, not `fine_labels`; torchvision rejects it and tries to download (no DNS). The standard copy is staged at:

```
/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100
```

with hashes:

| File | md5 |
|---|---|
| `cifar-100-python/train` | `16019d7e3df5f24257cddd939b257f8d` |
| `cifar-100-python/test` | `f0ef6b0ae62326f3e7ffdfab6717acfc` |

A server-local `shims/sitecustomize.py` (`md5 7a00590e9173f0ffee844531857c6328`) redirects a request for exactly `/data/cifar100` to that staged copy. The official `data_loader.py` is **not modified**. This shim is part of the R1-S execution protocol and must be reported alongside the data-loader hash; it cannot be silently treated as the native `/data/cifar100`.

### 3.3 Server runtime

```
PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python
RUN_PYTHONPATH=shims:src
RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
```

Without the LD path, PIL fails on `GLIBCXX_3.4.29`. The launcher exports both explicitly.

## 4. Metrics

Primary:

- `A_inc`: mean over tasks of `rows[t] = mean_{u<=t} acc(t,u)`.
- `A_last`: `rows[9]`, final average over all seen tasks.
- `Forgetting`: mean over `u<9` of `max_{t>=u} acc(t,u) - acc(9,u)`.
- `cur9`: `acc(9,9)`, final-task current accuracy (plasticity).
- `task0`: `acc(9,0)`, first-task retention (stability).
- Per-task `A_t` and the 55-point accuracy matrix.

Routing and state:

- `||g_D||` before/after each routed batch; B2/B3/B4 must keep them equal.
- `||g_plastic||` before/after (CE+AC path) to show APG is actually modulating.
- `K_trace` by task, `P_fro_norm` by task, `P_delta_fro`, `q_mean`, `q_saturated_fraction`.
- Spectral summaries of K and P (top eigenvalues / effective rank); not only final APG diagnostics.
- APG vs B3/B4 differences on the same metrics, paired by seed.

The aggregation script is `scripts/btapg_metrics.py`; its FACIL parsing was checked against `evidence/runs/official_30ep_lbi1_s1993` and reproduced `A_inc=53.128`, `A_last=40.2`, `Forget=15.389`, `cur9=42.8`, `task0=44.4`.

## 5. Decision rules

Use paired seed differences; do not select on a single best run.

1. **B2 clearly better than B0, B3 and B4** → proceed to R1-F 200-epoch validation. "Clearly" means the paired direction is consistent and the effect is larger than seed noise on `A_last`/`Forgetting`; the exact Gate C thresholds remain those in the parent protocol.
2. **B1 better than B2** → inspect whether the D-path correction is being over-protected. Do not conclude that all-gradient modulation is better from performance alone.
3. **B2 ≈ B4** → do not claim spectral geometry is effective; the gain may be a dose change.
4. **B2 ≈ B3** → mechanism evidence for geometric direction is insufficient; do not claim APG's structural role from a performance gain alone.
5. **All five arms similar** → first analyze state evolution and actual gradient modulation, then decide whether a full-budget run is worth it. Do not close the APG line on this screen alone.

A positive R1-S signal is necessary but not sufficient for R1-F; R1-F still uses the full Gate C/D adjudication.

## 6. Execution and artifacts

Launcher:

```bash
STAGE=R1S GPU_IDS="0 3 4 5" TRACK=server \
  PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python \
  RUN_PYTHONPATH=shims:src \
  RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
  ARCHIVED_ARGS=/data/hxz/official_repro/BiCyc/results_cf_lbi1/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1993/args-2026-11-25-21-51-15.txt \
  bash scripts/run_btapg_round1.sh
```

Expected layout:

```
results/BTAPG_R1S/
  args/{ARM}_s{SEED}.cmd.txt
  raw_logs/{ARM}_s{SEED}/
  apg_diag/{ARM}_s{SEED}.jsonl
  metrics/btapg_r1s_metrics.json
  tables/btapg_r1s_metrics.csv
  code_hashes/preflight_server.json
  code_hashes/toy_verification_server.json
```

The server dry-run manifest is `results/BTAPG_R1S/tables/dry_run_manifest_server.txt`; it must contain exactly 10 commands, all `nepochs 30`, seeds 1993/1994, and the five arms.

## 7. Status ledger

| Item | State |
|---|---|
| Code changes + local unit tests | done |
| Server worktree + preflight | done |
| Toy B0 equivalence + B1–B4 smoke | done |
| Real CIFAR-100 1-task × 1-epoch B2 smoke | done (`batches_per_epoch=19`, `stage=R1S`) |
| 10-command R1-S server dry run | done |
| 10 real 30-epoch runs | **done (2026-11-29; 10/10 complete, 55/55 points each)** |
| Metrics table / Gate decision | **done; Gate: no R1-F; see `research/BTAPG_R1S_REPORT.md`** |

Execution note: the first `B0_s1993` and `B4_s1993` attempts on GPU 0 hit
`CUDA error: an illegal instruction was encountered`; both were archived under
`results/BTAPG_R1S/raw_logs/failed_*` and excluded. Final `B0_s1993` and
`B4_s1993` were rerun on GPU 2; all other runs used GPUs 2–5. The final table
contains only 55-point runs and passes `scripts/btapg_metrics.py --strict`.

`B0_s1993` exactly reproduces the official 30-epoch baseline
(`A_inc=53.128`, `A_last=40.200`, `Forgetting=15.389`, `cur9=42.8`,
`task0=44.4`). This is a protocol check, not a new baseline.

No statement in this document should be read as a 200-epoch performance result.
