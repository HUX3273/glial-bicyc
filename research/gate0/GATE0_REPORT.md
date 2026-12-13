# Gate 0 Report — H6-RESET 200ep canonical revalidation

**Date:** 2026-12-13 (UTC+8)
**Branch:** `executor/h6-autoresearch` @ `0aca7e52bbf575a5b4aec66aca6eb3e7b136d6b3`
**Tree:** `5f880cc28812c63ed89b49b42703e4d31b73db63` (45 tracked files, clean worktree)
**Evaluator:** `src/official_metrics.py`, sha256 `276841266643d9f9d9ac091b1c54fe46355c600f2d24f923ee5aa3db02f1e811`
**Metric definition version:** `bicyc-iclr2026-appx-a3.2-eq27-v1`

---

## 1. Verdict

| Metric | Status |
|---|---|
| `A_last` | **VERIFIED** H6-RESET > Official B0 (all 3 paired seeds positive) |
| `A_inc` | **VERIFIED** H6-RESET > Official B0 (all 3 paired seeds positive) |
| `F_last` | **DIRECTIONAL ONLY** — 3-seed mean favorable, 1 of 3 paired seeds reverses, effect ≈ 0.88× B0 run-to-run sd |

**Overall label:** `VERIFIED_H6_REFERENCE_T10_A_LAST_A_INC` / `F_LAST_DIRECTIONAL_NOT_ROBUST`.

The historical three-metric claim is **partially confirmed and partly corrected**. The previous handoff numbers
(`A_last=53.317, A_inc=67.593, F_last=14.277` vs B0 `52.066, 66.854, 14.788`) contain two metric-definition
errors: `A_inc=67.593` was the **diagonal mean** (`mean_diag`), not the paper's stage-averaged incremental
accuracy; and B0's `Forget=66.854/16.431` pair shows the old evaluator's unclipped forgetting. Canonical
values are below.

---

## 2. Evidence identity (all sha256 re-verified against the archived manifests)

### 2.1 Candidate — H6-RESET, 200 epochs/task, CIFAR-100 B0-Inc10

| Seed | run_id | commit | base config sha256 |
|---|---|---|---|
| 0 | `H6-RESET_s0_e7b2946509ee_c97379ecb865_fsccl74_200ep` | `e7b2946509eefe699e0246096dbd840a49a40476` | `2d93f81d…b287` |
| 1 | `H6-RESET_s1_e7b2946509ee_c97379ecb865_fsccl74_200ep` | same | same |
| 2 | `H6-RESET_s2_e7b2946509ee_c97379ecb865_fsccl74_200ep` | same | same |

- `run_record.json` → `repo.dirty = false`, `argv --nepochs 200`, `--arm H6-RESET`, `--gpu 1`
- `runtime_identity.json` → `approach = bicyc_lebt_apg`, `requested_arm = instantiated_arm = H6-RESET`,
  `iusm_enabled = false`, `iusm_audit.events = 0`
- `config_hash.json` → `config_hash = 2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`
  (exactly `FROZEN_H6_EFF`, 27 keys, item-by-item match confirmed in `runtime_validation.json`)
- `source_manifest.json` → 134 files, `manifest_sha256 = ae5bb09585d86bb17f338f9320c492110e66277225a5f40c9a46362ae9fe18e5`

**Note on the old `run_iusm.py` entry point:** the runner executed at commit `e7b2946` was
`fsccl74/run_iusm.py` with `--arm H6-RESET`. The branch's current entry point is
`fsccl74/run_h6_reset.py`, which is a rename/refactor of the same arm with the metric path replaced by
`src/official_metrics.py`. The *method* (frozen config + `bicyc_lebt_apg` + IUSM off) is identical; the
*entry file* differs. This is an entry-point identity difference, not a method identity difference.

### 2.2 Baseline — Official BiCyc B0, 200 epochs/task, same protocol

| Seed | run dir | acc_tag sha256 |
|---|---|---|
| 0–4 | `full_budget_repro_v1/official/cifar100_icarl_bicyc_FULL200_OFFICIAL_s{0..4}` | verified OK (see `canonical_metrics.json`) |

- `preflight.json` → `upstream_commit = 73c9717621cfdb9d47d2a07b74809b1c2156a046` (official BiCyc ICLR 2026 code),
  repro branch `full-budget-repro-v1` @ `989ebd3a969c9f5d9394de8e67151cc3b4d04f82`, clean
- `args-*.txt` → `approach = bicyc`, `nepochs = 200`, `num_tasks = 10`, `nc_first_task = 10`,
  `batch_size = 256`, `classifier = bayes`, `distillation = projected_bi`, `pair_preserve = true`,
  `lamb = 5.0`, `lambda_bi = 5.0`, `lambda_cycle = 2.0`, `lr = 0.1`, `network = resnet18`, `seed = 0`
- Dataset identity **matches the candidate exactly**: `train md5 16019d7e3df5f24257cddd939b257f8d`,
  `test md5 f0ef6b0ae62326f3e7ffdfab6717acfc` (identical to `full_budget_repro_v1/preflight.json`)

**Baseline hyperparameters differ from H6 by design** (`lamb 5.0` vs `1.0`, `lambda_bi 5.0` vs `2.95`).
B0 is the official published configuration, not a re-tuned twin. Protocol, budget, dataset split, seed and
metric implementation are matched, which is the acceptance contract in `H6_CORE_PROTOCOL.md` §3.

---

## 3. Canonical metrics (`src/official_metrics.py`, K=10, n_i=10 ∀i)

### 3.1 Per seed

| Arm | Seed | A_last | A_inc | F_last |
|---|---:|---:|---:|---:|
| H6-RESET | 0 | 53.030 | 65.984 | 15.180 |
| H6-RESET | 1 | 53.410 | 66.149 | 13.820 |
| H6-RESET | 2 | 53.510 | 65.946 | 13.870 |
| **H6-RESET mean ± sd** | 0–2 | **53.317 ± 0.253** | **66.026 ± 0.108** | **14.290 ± 0.771** |
| Official B0 | 0 | 52.100 | 64.433 | 14.990 |
| Official B0 | 1 | 52.020 | 64.507 | 14.410 |
| Official B0 | 2 | 51.530 | 64.533 | 15.340 |
| Official B0 | 3 | 51.990 | 64.493 | 15.200 |
| Official B0 | 4 | 52.690 | 64.355 | 14.000 |
| **Official B0 mean ± sd** | 0–4 | **52.066 ± 0.414** | **64.464 ± 0.071** | **14.788 ± 0.565** |

### 3.2 Paired differences (candidate − B0, same seed)

| Seed | ΔA_last | ΔA_inc | ΔF_last (negative = better) |
|---|---:|---:|---:|
| 0 | +0.930 | +1.550 | **+0.190 (worse)** |
| 1 | +1.390 | +1.642 | −0.590 |
| 2 | +1.980 | +1.413 | −1.470 |
| **paired mean** | **+1.433** | **+1.535** | **−0.623** |

### 3.3 Improvement / B0-noise ratio

| Metric | 3-seed paired mean Δ | B0 run-to-run sd | ratio | verdict |
|---|---:|---:|---:|---|
| A_last | +1.433 | 0.414 | **3.5×** | robust |
| A_inc | +1.535 | 0.071 | **21.6×** | robust |
| F_last | −0.623 | 0.565 | **1.1×** | **not robust** |

H6's own `F_last` sd is 0.771 with one seed (s0, 15.18) above every B0 seed except s2. The T10 forget
advantage is therefore **seed-fragile**, not a stable property. Any protocol-generalization claim must not
lean on T10 `F_last`.

---

## 4. Corrections to the historical handoff record

| Quantity | Historical claim | Canonical value | Cause of difference |
|---|---:|---:|---|
| H6 `A_inc` | 67.593 | **66.026** | historical value was `mean_diag` (mean of diagonal), i.e. the current-task accuracy average — not the Eq. (27) stage-averaged incremental accuracy |
| H6 `F_last` | 14.277 | **14.290** | 3-seed mean of clipped per-task forgetting; numerically near-identical |
| B0 `Forget` | 16.431 (analysis CSV) | **14.788** | old evaluator did not apply the `max(0, ·)` positive-part truncation |
| B0 `A_inc` | 66.854 | **64.464** | old evaluator used the diagonal mean |

The `mean_diag` inflation is ≈ +1.57 pp for H6 and +2.39 pp for B0 — it flatters both arms, and it flatters
B0 more. This is why the old record looked like a narrower `A_inc` margin.

All historical files are preserved unmodified; nothing was overwritten.

---

## 5. Runtime validation (`research/gate0/runtime_validation.json`)

- `python 3.10.20`, `torch 1.12.1+cu102`, `torchvision 0.13.1+cu102`, `numpy 1.26.4`, `torchmetrics 0.11.4`,
  `cudnn 7605`, CUDA 10.2, 8× RTX 2080 Ti (11 GB each), 64 cores, 251 GB RAM, `/data` 446 GB free
- No DPCR/torchvision shim directory present in the current env (the recorded shim is not needed)
- `PYTHONPATH=src python -m unittest discover -s tests -v` → **3 tests OK**
- Import smoke: **24/24 modules OK, 0 errors**, including `approach.bicyc_lebt_apg`, `main_incremental`,
  `run_manager`, `fsccl74.run_h6_reset`
- MRO: `bicyc_lebt_apg.Appr → bicyc_lebt.Appr → bicyc_apg.Appr → bicyc.Appr → Inc_Learning_Appr → object`
- Method hooks present: `distill_bidirectional`, `_distill_routed`, `_adapt_routed`, `eval`
- `FROZEN_H6_EFF`: 27 keys, hash == `2d93f81d…b287`, `effective_config({}) == FROZEN_H6_EFF`

**Gate 0 status: PASSED.** Branch moves from `STRUCTURALLY_CLEANED / RUNTIME_VALIDATION_PENDING`
to `H6_CORE_READY` for the T10 reference identity, with the explicit `F_last` robustness caveat above.

---

## 6. What Gate 0 does *not* establish

1. It does not establish T20 (20 tasks × 5 classes) or any other protocol. Only T10 is verified.
2. It does not establish `F_last` superiority at a noise-robust level on T10.
3. It does not establish that H6 is task-/protocol-agnostic — the opposite is suspected (§7).
4. It does not certificate the old `run_iusm.py` summary fields, which remain wrong and are preserved as-is.

---

## 7. Immediate research lead opened by Gate 0

The frozen configuration encodes **absolute task indices and a fixed-length scale vector**:

```
GLIA_LEBT_START_TASK = 5          # LEBT switches on at the 6th task
GLIA_APG_START_TASK  = 6          # APG switches on at the 7th task
GLIA_LEBT_LAMBDA_TASK_SCALES = "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0"   # exactly 10 entries
```

For T10 the mechanisms activate at 50 % / 60 % of the sequence and the scale vector covers the whole
protocol. For T20 the same absolute indices activate at 25 % / 30 %, the 10-entry vector runs out after
task 10, and the *relative* schedule that was tuned on T10 no longer exists. This is a direct,
mathematically explicit task-position dependence inside H6's own schedule — precisely the class of
protocol leakage §2.1 forbids and the likely root cause of the T20 fragility recorded historically.

This is the first hypothesis to test in iteration 1 (see `ITERATION_LOG.md`).
