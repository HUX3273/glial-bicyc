# R363 Executor Report — QMC-GC-JD 10ep Screen

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 required two code-correctness fixes; after fixes,
all checks and 127/127 unit tests passed. Stage 1 P0 passed all four gates (8/10 terminal
coverage); P3 failed `F_last` and 70% coverage (12/20). Per taskbook, **stop and report**; no
tuning, no Stage 2 30ep, no 200ep, no algorithm redesign.

**Brain branch:** `brain/r363-qmc-gc-joint-decision`, PR #49, original HEAD
`d41bad15b880ccda8c94364599745a9065c49fef`. Executor fixes on `executor/r363-stage0-fix`:
`e8ce73d4` (missing `import math`), `70e1a2e1` (register `QMC-GC-JD` in quadrature mode map).
Final validated HEAD `70e1a2e188d08959b7b326bc7f01e5a6dfc24667`, clean worktree.

---

## Stage 0 — code and identity validation

- Original Brain HEAD failed targeted tests: `NameError: name 'math' is not defined` in
  `src/approach/h6_qmc_joint_decision.py::_lowrank_old_scores` (line 178). Fixed with a single
  `import math` (no algorithm change).
- First launch of the fixed branch failed at Appr construction:
  `quadrature_state_mode='qmc_gaussian_closure' is only valid for variants PGQ/QMC-GC/QMC-GC-DS`,
  because `pgq_state.VARIANT_TO_MODE` lacked `QMC-GC-JD`. Fixed by registering the variant.
  Both failed attempts are preserved (`*_ABORTED_*`, `*_attempt1.log`).
- After fixes: targeted tests 5/5 OK; full suite 127/127 OK.
- Config checks: `QMC-GC-JD` → `quadrature_state_mode=qmc_gaussian_closure`,
  `use_qmc_joint_decision_loss=True`, **R362 `use_qmc_decision_transport_loss=False`**,
  continuous gate/drift refresh off; `lambda_bi=2.95`, margin/probes/RMAR off.
- Dynamic checks (`stage0_verification.json`):
  - `build_current_task_support()` matches official `create_distributions()` means and raw
    covariance with max abs difference **0.0** on matched data/transform;
  - Woodbury low-rank scores match dense official precision (unit test, <2e-5);
  - global CPU/CUDA RNG unchanged by current-task Gaussian statistics and joint loss;
  - joint decision gradients finite and confined to the adapter — no gradient to backbone,
    old means/covs, teacher precision, or current-task statistics;
  - conflict projection preserves base descent direction; decision gradient fraction **0.25**;
  - both unrouted and routed adapter paths hooked; first no-old-class task uses the original
    base backward path; run identity records candidate ID, source manifest, QMC mode/seed.
- Candidate run config hash: `5dd20275e370`.

---

## Stage 1 — 10ep seed0 screen

Candidate runs: P0 `R363_JD10_P0_s0` (GPU1, rc=0, 845.4s), P3 `R363_JD10_P3_s0` (GPU2, rc=0,
1,838.7s). Baseline: existing official B0-H6WEIGHT 10ep seed0 from R351 (lambda_bi=2.95,
matching class order/data hashes), not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.96 | 17.53 | PASS (+1.43) |
| P0 | A_inc | 30.641 | 30.094 | PASS (+0.547) |
| P0 | F_last | 9.23 | 10.24 | PASS (−1.01) |
| P0 | terminal positive tasks | **8/10** | — | PASS (≥7) |
| P3 | A_last | 8.37 | 7.42 | PASS (+0.95) |
| P3 | A_inc | 21.138 | 20.947 | PASS (+0.190) |
| P3 | F_last | **14.08** | 12.78 | **FAIL (+1.30)** |
| P3 | terminal positive tasks | **12/20** | — | **FAIL (<14)** |

P0 terminal deltas (pp): `[−2.7, +0.7, +1.4, +1.8, +1.2, +4.4, +5.0, +1.9, +1.9, −1.3]`
→ 8/10 positive, with Task 6 +4.4 and Task 9 +1.9.
P3 terminal deltas (pp): `[−10.4, −3.6, −2.6, +1.4, +5.8, −1.0, +4.8, +4.0, −5.8, +1.6,
+2.0, 0.0, +6.6, +0.4, −2.0, +7.0, +5.4, −0.8, +5.6, +0.6]` → 12/20 positive.

Relative to R362 10ep: P0 coverage improved 7/10 → 8/10; P3 coverage 10/20 → 12/20 and
F_last 16.92 → 14.08. This is descriptive only; R363 still fails the registered P3 gate.

`P_w` is not emitted by `official_metrics.py` in this code version; it is the derived
`A_last + F_last` and is not an independent gate.

---

## Stop decision

Taskbook: if either protocol fails Stage 1, stop and report; do not tune in place. P3 fails
`F_last` and coverage, so:
- **Stage 2 (30ep × 3 seeds) not started.**
- **Stage 3 (200ep) not started.**
- No loss dose, QMC node count, candidate config, or optimizer setting was changed after the run.

Return to Brain with complete Stage 0/1 evidence. The candidate is not rejected globally (P0
improved), but it is not eligible for 30ep under the registered gate.

---

## Deliverables preserved

- `research/r363_forensics/`: `R363_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, scripts.
- Raw matrices, logs, manifests remain on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R363_JD10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R363_JD10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r363_runs/logs/`.
- Failed Stage 0/attempt-1 artifacts preserved as documented above.
