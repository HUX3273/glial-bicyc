<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6 newborn prototypes pool unflipped and horizontally flipped features (equal weight) although canonical eval classifies only unflipped single-view features; by exact two-group ANOVA this injects a -d/2 prototype direction shift and a rank-1 phantom covariance term [n/(2(2n-1))]*d*d^T along view-discrepancy direction, distorting correlation precision P_c differently across cohorts and increasing cross-task interference. Initializing H6-AR newborn prototypes with unflipped mean mu0 and within-view covariance mean 0.5(Cov0+Cov1) removes that contamination and improves P0/P3 terminal coverage with unchanged transport, losses and readout code.", "falsifier": "If diag/apg_s0.jsonl lacks one c060_view_matched_birth record per task with vmwb_applied=1 and calls==n_classes, or if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or dgap (cross-task tag-taw gap change vs B0) does not improve on P0/P3, or 30ep coverage/deltas fail, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C060 — VMWB: View-Matched Within-View Birth Moments (Candidate B)

- Candidate ID: C060  |  Task: `evolve_C059_01_0ad8ebff` (variant_index 1, Candidate B of C059/C060)
- Worktree base: `2e38e36b2b41ec43a246f3e96da3530edc20f2a2` (C015 `7dfec324` lineage; `src/`, `tests/` identical to C015)
- Status: IMPLEMENTATION_READY (formal experiments and Gate adjudication are Controller-owned)

## 1. Evidence and hypothesis

Canonical `acc_tag` is produced by `OfficialAppr.eval` (via `run_h6_reset.py` `patch_eval_official`) on `tst_loader`:
single forward `features = self.model(images)` on unflipped test-preprocessed images, then
`argmin_c (u_hat - v_c)^T P_c (u_hat - v_c)` with `u_hat = L2norm(f)`, `v_c = L2norm(mu_c)` and
`P_c = inv(norm_cov(shrink_cov(covs[c], 3)))`.

Meanwhile `bicyc.py:549-594` `create_distributions` (untouched by all C001–C058) collects features using
`val_loader.dataset.transform` (`val_dset`/`tst_dset` both use `tst_transform` per `data_loader.py:351-352`),
runs `self.model(images)` AND `self.model(torch.flip(images, dims=(3,)))`, and **pools both views as `2n` rows**
into one `mean()` and `torch.cov` — mixing two different view distributions that the test-time readout never mixes.

Exact finite-sample identity for equal group size `n` (`c_v` per-view unbiased covariances, `d = mu0 - mu1`,
`cov_within = 0.5*(c0+c1)`):
```
mu_pool  = mu0 - d/2
cov_pool = [2(n-1)/(2n-1)] * cov_within + [n / (2*(2n-1))] * d d^T
```
So pooled birth injects (a) a `-d/2` prototype direction bias (angle `arccos(<mu0, mu_pool>/(||mu0|| ||mu_pool||))`
after L2 normalization) and (b) a rank-1 phantom variance term of trace `alpha_n ||d||^2` absent from unflipped test
features (Sherman–Morrison lowers precision along `d` and correlated directions -> wider acceptance lobe along a
non-discriminative axis). Flip asymmetry `d` varies by class and birth cohort (LEBT/APG routing and budget change
view equivariance differently across tasks), producing **cohort-varying `P_c` distortion** that increases cross-task
competition interference — directly matching our measured C015 decomposition (`dtag = dtaw + dgap`):
P0 10ep `+1.44 = +2.35 + (-0.91)`, P3 10ep `+1.94 = +3.98 + (-2.04)` (t8 `dtaw +13.6` eaten by `dgap -14.4`),
30ep P3 t1..t5 `dtaw` non-negative while `dgap = -1.0..-4.0`.

**C060 hypothesis**: initializing H6-AR newborn prototypes with unflipped mean `mu* = mean(F0)` and average
within-view covariance `cov* = 0.5*(Cov(F0)+Cov(F1))` removes both systematic contaminations with **zero new
hyperparameters**, aligns newborn prototype centers and precision ellipsoids with single-view evaluated features,
reduces cross-task interference (`dgap` less negative) while retaining `taw`, and improves P0/P3 terminal coverage.

## 2. Why `mu0` and `cov_within` (not pooled mean or single-view covariance alone)

- `mu0` is unbiased for unflipped test feature mean; keeping `mu_pool` while fixing covariance was tested in a
  synthetic 12-seed CPU toy chain and lost most of the gain (see `research_evidence.md` section 4: `mupool_covwithin`
  `dA_last` `-0.02` on P0-like vs `mu0_covwithin` `+0.11` with 10/12 seeds positive).
- `cov_within = 0.5*(c0+c1)` is unbiased for common single-view covariance under view symmetry and has lower Monte
  Carlo variance than `Cov(F0)` alone, while excluding the `alpha_n d d^T` between-group term and restoring the exact
  `n-1` within-group Bessel weight instead of pooled `2n-1` mixing.

## 3. Code map

- New `src/approach/h6_c060_vmwb.py`:
  - `vmwb_enabled(cfg, variant=None)` — requires `GLIA_H6_VARIANT == "H6-AR"` and config flag True.
  - `compute_view_matched_moments(f0, f1)` — validates shapes/`n>=2`/finite, returns `(mu0, cov_within, stats)`
    with exact ANOVA reconstruction check and all scalar diagnostics (pure detached ops, no RNG).
  - `summarize_birth_records(rows)` — per-task aggregation.
- `src/approach/bicyc_lebt.py`:
  - `_c060_birth_override_active` and `@torch.no_grad()` `_c060_create_birth_moments` (exact parent dataset class /
    `val_loader.dataset.transform` / `batch_size=128, shuffle=False` / label index `c + self.task_offset[t]` /
    `shrink_cov` / `diag` handling / atomic `torch.cat` append; clean pre-append fallback if a class has `<2` samples).
  - `create_distributions`: single line `out = super().create_distributions(...)` branched; all parent post-lines
    (`_pgq.on_birth` on appended `self.means/self.covs`, `record_task("birth")`, `_ln_acc` reset, etc.) unchanged.
  - Telemetry: one `c060_view_matched_birth` record per task via `self._apg_emit` into `diag/apg_s0.jsonl`.
- `src/approach/h6_invariant_ops.py`: `use_view_matched_birth_moments: bool = False` appended to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `"H6-AR"` only enables `use_view_matched_birth_moments=True`.
- `tests/test_h6_c060_vmwb.py`: 10 CPU tests.
- Research files: `research/h6_autoresearch/variants/C060/{research_spec.md,research_pseudocode.md,research_evidence.md,scientific_fields.json}`.

## 4. Invariants

- `src/approach/bicyc.py` **not modified** -> official B0 `bicyc.Appr` prototype creation bit-identical.
- Flag off / non-H6-AR variant / bad dataset metadata: `else: super().create_distributions(...)` runs with no extra
  forward or RNG change; verified `torch.equal` on `means`, `covs`, `covs_raw` against `OfficialAppr.create_distributions`.
- Transport (`_adapt_unrouted_quadrature` / `_adapt_routed`), QMC `map_class` formulas, `covs_raw` pre-onset sync rule,
  backbone losses and gradients, LEBT `P_A/P_D/C_slow`, APG `P/P_old/exposure_gain`, `train_loop` `covs_inverted` formula,
  `eval`, `official_metrics.py`, `FROZEN_H6_EFF` hash `2d93f81d...b287`, optimizer/schedule and pinned files untouched.
- No new scalar weight or protocol-specific parameter; no task-count/protocol branch; `t` used only for parent
  `self.task_offset[t]` indexing and telemetry `task` field.

## 5. Verification (server independent-copy CPU)

- Local and remote AST `rc=0`; `PYTHONDONTWRITEBYTECODE=1`; no GPU used; no formal training run by Worker.
- Code round `code_r1` (fresh remote dir `/tmp/h6_c059_task_c060_code_r1`, base `git archive` of `2e38e36b...` +
  5 payload code/test files, per-file SHA256 **0 mismatches**, remote dir removed `rc=0`):
  - `tests/test_h6_c060_vmwb.py`: **10/10 passed, `rc=0`**.
  - 13 related regression modules (`test_h6_c015_support_pold_calibration`, `test_h6_invariant_ops`, `test_r341_pgq`,
    `test_scope_inert`, `test_h6_affine_support`, `test_h6_c009_separability_apg_exposure`, `test_r346_capsules`,
    `test_r342_1_readout_parity`, `test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`,
    `test_apg_refresh_cadence`, `test_r343_stage1_wiring`): **95/95 passed, `rc=0`**.
- Final complete-payload verification (`final`, all 10 deliverable files including this card) run on server CPU
  after final file edits; exact manifest size, SHA256 match and pass counts reported in bundle `verification_plan`.

## 6. Formal experiment plan (Controller-owned)

- Controller creates C060 commit from `variant_worktrees[1]`; `GLIA_H6_VARIANT=H6-AR`, frozen base hash
  `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`, matched official B0 per protocol/budget/seed.
- Live `task.gates` and `stage_config.json` verified read-only (identical to prompt summary, v3_strict):
  - 10ep seed `[0]` on P0/P3 -> all six signed deltas strictly `> 0` and terminal coverage P0 `>= 8/10`, P3 `>= 16/20`
    (coverage counts `cand[-1] >= B0[-1]`).
  - 30ep seed `[0]` only if 10ep passes -> same thresholds.
  - 200ep seeds `[0, 1]` only if 30ep passes -> six 2-seed mean signed deltas `> 0` and per-seed coverage `>= 80%` on both.
- Mechanism audit in `diag/apg_s0.jsonl`: `event="c060_view_matched_birth"` present on all `T` tasks (`task = 0..T-1`),
  `calls == n_classes` (`10` P0 / `5` P3), `vmwb_applied == 1`, `between_var_frac_mean > 0` (birth phantom variance
  removed), `anova_recon_rel_err_max < 1e-5`; cohort profile of `mu_ang_shift_deg_mean` and `between_var_frac_mean`.
- Canonical audit: `acc_tag` and `acc_taw` decomposed per task into `dtag = dtaw + dgap` vs B0 and C015, inspecting
  P0 t1/t5/t7/t8/t9 and P3 t5/t8/t11/t13/t14/t19 specifically, not aggregate deltas alone.

## 7. Falsifiers

- Missing/non-uniform `c060_view_matched_birth` records, `calls != n_classes`, zero moment shift on all tasks, or
  non-H6-AR/flag-off changes -> inert or dispatch failure.
- Active VMWB yet `dgap` fails to improve on P0/P3 -> cross-task interference reduction pathway falsified.
- 10ep v3_strict any delta `<= 0` or coverage below threshold -> stage 10ep failure (no promotion).
- 30ep/200ep gate failures per live `task.gates` -> long-horizon transfer falsified.
