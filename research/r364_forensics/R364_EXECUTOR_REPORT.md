# R364 Executor Report — QMC-GC-TCJD

**Status:** `STOPPED_AT_RUNTIME_FAILURE`. Stage 0 passed after one local correctness fix.
Stage 1 performance runs **crashed at the first APG-active boundary** with
`torch.linalg_cholesky: factorization could not be completed ... leading minor of order 42`
inside the shared QMC-GC Gaussian state recursion. No canonical metrics exist; no tuning,
no further fix, no Stage 2/3.

**Brain branch:** `brain/r364-qmc-gc-temporal-cycle-jd`, PR #50, original HEAD
`a0f0b07b39d336fe3994c2878529906c61bd5315`. Executor Stage 0 fix on
`executor/r364-stage0-fix`: `5e778e4d8` — relative-eigenvalue Cholesky fallback for the
*ephemeral old-Gaussian support generator only* (not stored classifier statistics). Final
validated HEAD `5e778e4d867ab2c635cae875f75ebaf5b1abcc8d`.

---

## Stage 0 — code and identity validation

- Targeted tests: **11/11 OK**; full suite: **133/133 OK**.
- Config: `QMC-GC-TCJD` → `qmc_gaussian_closure`, `use_qmc_joint_decision_loss=True`,
  `use_qmc_temporal_adjustment=True`, `use_qmc_adapter_cycle=True`, R362 loss off,
  continuous gate/drift refresh off; `lambda_bi=2.95`, margin/probes/RMAR off.
- `QMC-GC-JD` config remains unchanged: temporal/cycle flags false, joint decision true.
- Temporal checks: Q state expands across tasks without resetting seen classes; Q update reads
  only real minibatch labels (synthetic joint-query labels ignored); balanced fixed point has
  finite loss; absent old classes' negative weight decays while new-class weight grows.
- Cycle checks: D_g parameters frozen; cycle loss finite; gradients reach A_g only (D_g grads
  none); cycle is present in both unrouted and routed adapter paths; 25% conflict projection
  remains active after cycle is added to base loss.
- All Stage 0 artifacts preserved in `stage0_verification.json`.

One Stage 0 correctness fix was required before training: the original support generator used
the shared absolute-eigenvalue Cholesky helper on already-degraded transported covariances and
raised `LinAlgError` at the first adapter step. The local fix adds a relative floor only for
synthetic support generation; it does not alter stored means/covs/precision or the official
evaluator.

---

## Stage 1 — attempted 10ep seed0 screen

Runs: P0 `R364_TCJD10_P0_s0` (GPU1), P3 `R364_TCJD10_P3_s0` (GPU2), both rc=1.
They reached the sixth task (0-based `t=6`, **first APG-active boundary**) and failed during
the task-boundary QMC state write:

```
bicyc_lebt.py:1589 _adapt_routed -> pgq_state.map_class -> cloud_from_gaussian
 -> safe_cholesky_pgq -> torch.linalg.cholesky
torch._C._LinAlgError: factorization could not be completed because the input is not
positive-definite (the leading minor of order 42 is not positive-definite)
```

Diagnostic telemetry immediately before the failure:
- P0: `task=6 step=500 ... cyc=14.6 conflict=True` (cycle loss grew from ~2.5–4.8 at tasks 2–4).
- P3: `task=6 step=200 ... cyc=1.89e+03 conflict=False` (cycle loss grew from ~8.49 at task 3).

Interpretation (fact, not a new mechanism claim): the adapter-refit bidirectional cycle term
became unstable and produced near-singular transported old Gaussian covariances at the first
APG boundary, so the unchanged QMC-GC state recursion could not factor them. This is a
candidate algorithm/runtime instability, not a Stage 0 unit-test error. Fixing the shared
`safe_cholesky_pgq` or changing the cycle dose would be an algorithm modification and is not
authorized in this stage.

**No canonical metrics were produced.** The 70% coverage gates were not evaluated.

---

## Stop decision

- No tuning in place; no shared QMC state-recursion change; no cycle-dose change.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with exact failure location, boundary, telemetry, and preserved logs.

## Deliverables preserved

- `research/r364_forensics/`: `R364_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `stage0_verify.py`, launch/analysis scripts.
- Raw failed run dirs, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R364_TCJD10_*`,
  `/data/hxz/fsccl74_h6_autoresearch/r364_runs/logs/`.
- First attempt (original Brain HEAD, Cholesky crash in support generator) preserved as
  `*_ABORTED_cholesky` / `*_attempt1.log`; second attempt (after fix) preserved as the failed
  Stage 1 logs above. No files overwritten.
