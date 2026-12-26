<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Boundary refit constrains A_g only on narrow current-task pairs, warping the relative Gram shape of stored old prototypes off pair support and raising cross-task interference; adding a gauge-free (translation/rotation/scale invariant) centered trace-normalized Gram shape loss w*||G(A_map(M))-G(M)||_F^2/||G(M)||_F^2 with fixed w=2.0 to boundary refit preserves inter-prototype shape while leaving global frame motion free, reducing cross-task interference and improving terminal coverage on P0 and P3.", "falsifier": "If diag/apg_s0.jsonl lacks one c059_pgst record per post-task-0 boundary with enabled=1, calls==steps>0 and first_shape_grad_norm>0, or if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or dgap (cross-task tag-taw gap change vs B0) does not improve on average on P0/P3, or 30ep coverage/deltas fail, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C059 — PGST: Prototype-Gram Shape-Consistent Boundary Transport (Candidate A)

- Candidate ID: C059  |  Task: `evolve_C059_01_0ad8ebff` (variant_index 0, Candidate A of C059/C060)
- Worktree base: `2e38e36b2b41ec43a246f3e96da3530edc20f2a2` (C015 `7dfec324` lineage + harness sync; `src/`, `tests/` identical to C015)
- Status: IMPLEMENTATION_READY (Controller owns formal experiments and Gates)

## 1. Scientific evidence and hypothesis

Canonical `acc_tag` uses `OfficialAppr.eval` via `patch_eval_official` (`run_h6_reset.py:81-101`):
unit-normalized chord `u_hat - v_c` under `P_c = inv(norm_cov(shrink_cov(covs[c],3)))`.
Comparing canonical `acc_tag` with `acc_taw` (within-task argmin only) on server immutable runs vs B0 shows
that **C015's advantage is within-task feature quality (`dtaw`), partially cancelled by cross-task prototype
interference (`dgap`)**:

- P0 10ep: `dtag +1.44 = dtaw +2.35 + dgap -0.91`; `dtaw > 0` on 10/10 tasks, yet t9 (`+0.9` eaten by `-2.9`),
  t5 (`+1.6` vs `-1.9`), t1 (`+1.2` vs `-1.2` tie 0.0), t7 (`+2.0` vs `-1.8`), t8 (`+2.8` vs `-2.4`) are thin/negative.
- P3 10ep: `dtag +1.94 = dtaw +3.98 + dgap -2.04`; failing tasks t8 (`dtaw +13.6`, `dgap -14.4` -> `-0.8`) and
  t19 (`+11.0`, `-13.6` -> `-2.6`) have large within-task gains completely cancelled by cross-task interference.
- 30ep P3 t1..t5: `dtaw = [-0.2,0.0,+2.2,-0.6,-0.6]` (no within-task degradation) while
  `dgap = [-3.2,-4.0,-2.4,-1.4,-1.0]` causes terminal `-3.4,-4.0,-0.2,-2.0,-1.6` (coverage 13/20).

Sibling C057 (`123d95c8`) cut boundary refit LR ~4x -> `tag` collapsed to ~0% on P3 early tasks while `taw` stayed
~55%, with between-scatter `btr` falling 321->185.8 at t=5 (vs C015 321.0) and ->110.6 by t=19 (vs C015 873.8).
That falsifies "boundary refit is over-driven"; the refit actively separates stored prototype clouds in the new frame.
Sibling C058 (`b7739d2f`) added raw-coordinate `||D_g(A(u)) - u||^2` (w=0.678): its penalty reduced its own residual,
but warm residual exploded `4.49 -> 2749` by t7 and P0 covariance trace hit 330,923 (434x C015) -> non-PD Cholesky at t7.

**C059 hypothesis**: boundary refit supervises `A_map` only on narrow current-task pairs, so its off-support action
anisotropically warps the relative Gram shape of stored prototypes (cross-cohort geometry). Penalizing ONLY the
gauge-free Gram shape error of `A_map(M)` relative to `G(M)` — with `w=2.0` fixed for all protocols — preserves
inter-prototype constellation shape while leaving global translation, rotation and scale completely free to track
the new backbone frame, reducing cross-task interference (`dgap`) and improving P0/P3 terminal coverage.

## 2. Exact mathematics

For `M = old_means ∈ R^{n×S}` (detached) and `Y = A_map(M)` (differentiable w.r.t. `A_map` parameters):
`Xc = X - mean_rows(X)`, `G(X) = Xc Xc^T / sum(Xc^2)` (unit-trace symmetric PSD Gram, rank <= min(n-1, S)).
`L_shape = ||G(Y) - G(M)||_F^2 / ||G(M)||_F^2`, `L_refit_new = L_refit_parent + w * L_shape` with `w = 2.0`.

- Invariance: `G(s (Y Q^T) + t 1^T) = G(Y)` for any `s != 0`, orthogonal `Q`, vector `t`.
- Gradient null directions: `<∇_Y L_shape, Y_c> = 0` and `Σ_n ∇_{Y_n} L_shape = 0` (pure shape torque; cannot reward
  norm inflation — exact antithesis of C058's scale-exploding residual).
- Pure matmul implementation: no Cholesky, no matrix inverse, `||G(M)||_F^2` precomputed Python float constant.

## 3. Code map

- New `src/approach/h6_c059_pgst.py`: `pgst_enabled` (H6-AR env + config flag double gate), `pgst_weight`,
  `gram_normalize`, `build_pgst_context`, `pgst_raw_loss`, `snapshot_params`, `pgst_add_loss` (first-batch gradient
  norm probe via `autograd.grad(retain_graph=True)`), `pgst_finalize`.
- `src/approach/bicyc_lebt.py`:
  - `_c059_start_boundary` / `_c059_emit_boundary` methods;
  - `_adapt_unrouted_quadrature`: `map_fn = adapter` (same map used in `_pgq.map_class`), loss added before
    `loss.backward()`, `steps` after `optimizer.step()`, one `c059_pgst` JSONL record via `_apg_emit`;
  - `_adapt_routed`: `map_fn = A_g` (exact `ctl.wrap(adapter, "A")` used in refit and `_pgq.map_class`), same 3 hook points.
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig` appends `use_prototype_gram_shape_transport: bool = False`
  and `prototype_gram_shape_weight: float = 2.0`.
- `src/approach/glia61/config.py`: `H6-AR` entry only sets `use_prototype_gram_shape_transport=True`.
- `tests/test_h6_c059_pgst.py`: 10 CPU contract tests.
- Research docs: `research/h6_autoresearch/variants/C059/{research_spec.md,research_pseudocode.md,research_evidence.md,scientific_fields.json}`.

## 4. Invariants

Flag off or non-H6-AR variant: `build_pgst_context` returns `None` before any forward/eval/RNG call; no loss term
added; `means`, `covs`, `covs_raw`, `_pgq.state_sha256()` bit-identical (verified in test). Backbone losses/gradients,
QMC state write formulas, `covs_raw` semantics, optimizer and LR schedule, LEBT `P_A`/`P_D`/`C_slow`, APG `P`/`P_old`/
`exposure_gain`/`pold_w`, readout `covs_inverted` code, `bicyc.py`, `FROZEN_H6_EFF` hash `2d93f81d...b287`, B0 and all
protected/pinned files are untouched. Weight 2.0 is identical for every protocol (no protocol-literal or task-count branch).

## 5. Verification (server independent-copy CPU)

- Local & remote AST parse `rc=0`; zero `__pycache__`/`.pyc` artifacts created by AST parse.
- Round `code_r3` (fresh remote dir `/tmp/h6_c059_task_c059_code_r3`, `git archive` base `2e38e36b...` + payload,
  per-file SHA256 **0 mismatches**, dir removed `rc=0`):
  - `tests/test_h6_c059_pgst.py`: **10/10 passed, `rc=0`**.
  - 13 related regression modules (`test_h6_c015_support_pold_calibration`, `test_h6_invariant_ops`, `test_r341_pgq`,
    `test_scope_inert`, `test_h6_affine_support`, `test_h6_c009_separability_apg_exposure`, `test_r346_capsules`,
    `test_r342_1_readout_parity`, `test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`,
    `test_apg_refresh_cadence`, `test_r343_stage1_wiring`): **95/95 passed, `rc=0`**.
- Final complete-payload verification (all files including this card and updated `scientific_fields.json`) is run
  again after final edits and recorded in the submitted bundle `verification_plan` (SHA256 manifest + 10/10 + 95/95).
- Worker ran **no GPU training and no formal training of any kind**.

## 6. Formal experiment plan (Controller-owned)

- Formal identity: H6-AR variant `GLIA_H6_VARIANT=H6-AR`, `frozen_base_hash=2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`,
  matched official B0 reference (`b0_10ep.json`, `b0_30ep.json`, `b0_200ep.json`), live `task.gates` and `stage_config.json`
  (verified equal to prompt summary: v3_strict, 10ep/30ep seed `[0]`, 200ep seeds `[0,1]`).
- Stages: 10ep seed 0 (P0, P3) -> 30ep seed 0 (only if 10ep passes) -> 200ep seeds `[0,1]` (only if 30ep passes).
  Gate criteria: six signed deltas strictly `> 0` (10/30ep per seed0; 200ep 2-seed means) AND terminal coverage
  (`count(cand[-1] >= B0[-1])`) `>= 8/10` P0 and `>= 16/20` P3 (per seed on 200ep).
- Mechanism audit: `diag/apg_s0.jsonl` one `c059_pgst` record per boundary (`task` 1..T-1): `enabled=1`, `calls==steps>0`,
  `first_shape_grad_norm > 0`, finite `shape_loss_*`, `proto_rel_rms_shift` bounded (no explosion), `pgst_applied=1`.
  `diag/lebt_s0.jsonl`: `lebt_old_between_trace` per class does not collapse as in C057.
- Canonical mechanism readout: recompute `acc_tag` and `acc_taw` decomposition `dtag = dtaw + dgap` per task and compare
  with C015 and B0; inspect specific borderline tasks (P0 t1/t5/t7/t8/t9, P3 t5/t8/t11/t13/t14/t19).

## 7. Falsifiers

- Missing/non-finite `c059_pgst` records, `calls != steps` or `calls == 0`, `first_shape_grad_norm <= 0`, or flag-off
  behavior change -> mechanism inert or dispatch wrong.
- Verified active mechanism but `dgap` does not improve on average on P0/P3 (improvement only from `taw` reshuffle)
  -> cross-task shape hypothesis not supported by its causal pathway.
- 10ep v3_strict: any six signed delta `<= 0`, P0 coverage `< 8/10`, or P3 coverage `< 16/20` -> stage failure.
- 30ep / 200ep gate failure as specified in live `task.gates`.
