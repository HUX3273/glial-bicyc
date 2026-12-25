# C046 — Research Evidence

## A. Source locations (mutable scope, read directly)

- `src/approach/bicyc.py`
  - `Appr.eval` (lines ~681–714): the **true canonical readout** reached by
    `patch_eval_official`'s `super(lebt_mod.Appr, self).eval`. Computes
    `diff = F.normalize(features) − F.normalize(self.means)` when
    `is_normalization` (set by `--normalize` in `run_h6_reset.py`), then
    `res = diff @ self.covs_inverted`, `dist = res · diff`, `argmin`.
  - `Appr.train_loop` (lines ~359–365): `covs[i] =
    _symmetrize(shrink_cov(self.covs[i], 3))` then `covs = norm_cov(covs)` and
    `self.covs_inverted = torch.linalg.inv(covs)` — precision `P_c = R_c^{-1}`
    of a correlation matrix with unit diagonal and trace `D = 64`.
  - `Appr.__init__`: `self.covs_inverted = None` initially.
- `src/approach/bicyc_lebt.py`
  - `Appr.eval` (line ~859): calls `_evaluate_raw_gate` and `super().eval`
    when `lebt_active`; **not** the function called by `official_eval`.
  - `Appr._evaluate_raw_gate` (line ~1710): reads `self.covs_inverted` too,
    plus a raw gate blend; bypassed by `official_eval`.
- `fsccl74/run_h6_reset.py`
  - `patch_eval_official` (lines ~81–101): wraps `lebt_mod.Appr.eval` as
    `official_eval`, which under `lebt_active` records `_official_history` and
    calls `super(lebt_mod.Appr, self).eval(t, val_loader)`. In the H6 class
    MRO (`bicyc_lebt_apg.Appr → bicyc_lebt.Appr → bicyc_apg.Appr → bicyc.Appr
    → …`), `bicyc_apg.Appr` defines no `eval`, so this resolves to
    `bicyc.Appr.eval`.
- `src/approach/bicyc_lebt_apg.py`
  - `Appr.post_train_process`: calls `super().post_train_process` then parent
    telemetry; C046 appends `_c046_apply_readout_precision_trace_equalization`
    at its end (after every parent hook), so training/transport/telemetry all
    observe untouched precisions.
- `src/approach/h6_invariant_ops.py`
  - New `equalize_precision_traces(precisions, target_trace=None)` +
    `H6InvariantConfig.use_readout_precision_trace_equalization = False`.
- `src/approach/glia61/config.py`
  - `candidate_h6_config("H6-AR")` is the only place the flag becomes `True`;
    `FROZEN_H6_EFF` (hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`)
    is untouched.
- `src/approach/pgq_state.py` / `lebt_controller.py` / `h6_invariant_ops.py`
  readers of `covs_inverted`: C016/C018/C020 paths and `h6_support_probes`
  are off in H6-AR; `r346_capsule` copies into a diagnostic sidecar dict only;
  `main_incremental.py` stage loop runs after `post_train_process`.

## B. Historical experiment / candidate-ID evidence used

- **C015** (sha `7dfec3241f23`): 10ep seed0 pass at exactly 8/10 (P0) and
  16/20 (P3) with all six deltas positive (P0 `+1.440/+0.469/+1.730`, P3
  `+1.940/+0.909/+0.740`); 30ep failure (P0 5/10, `d_F_last=-0.430`, P3 13/20).
  Evidence: `autoresearch-evidence:research/h6_autoresearch/candidates/C015/10ep/...`,
  `knowledge_archive/C015.md`.
- **C041** (`505a1652de79`), **C042** (`63e18f45e3e7`), **C043**
  (`d79b64a78e74`), **C044** (`a91dcbaba189`): all 10ep `ALGORITHM_GATE_FAILED`
  solely on coverage (P0 7/10 except C043 4/10; P3 15/20 except C044 12/20 and
  C043 14/20) while every aggregate delta stayed positive. Per-task final
  deltas from immutable `acc_tag_matrix.json`: C015 P0
  `[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`, P3
  `[2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]`;
  C042 P0/P3 similar with t9/t19 negative and zero forgetting.
- **C036** (sha `aec5e32e504e`): its `covs_inverted_readout` buffer produced
  `acc_tag` matrices identical cell-for-cell to C015 — proving that only
  `self.covs_inverted` itself is consumed by canonical eval. C046 edits exactly
  `self.covs_inverted`.
- **C043** (sha `d79b64a78e74`): pooling `self.covs` correlation shapes dropped
  P0 to 4/10 and flipped all six P0/P3 deltas negative — evidence that touching
  `self.covs` disturbs transport/LEBT jointly, not evidence against an
  eval-only precision-scale rule.
- **C016** (sha `1bb0b11cc14f`): cov-gauge trace freeze at birth hurt P3
  (12/20) — C046 does not normalize sampling-cloud covariance or state traces;
  it only equalizes the readout's per-class quadratic-form scale.
- **C035/C036/C040 lessons**: auditability requires candidate-specific
  structured records; C046 emits `c046_readout_precision_trace_equalization`
  via `_apg_emit` into the official `apg_s<seed>.jsonl` channel whose line
  count is reported in `mechanism_diagnostics/diag_counts.json`.

## C. Key observed facts that motivated H-B1

1. Canonical `acc_tag` is `argmin_c (u − m_c)ᵀ P_c (u − m_c)` on the unit
   sphere (`u`, `m_c` L2-normalized; `P_c = R_c^{-1}`).
2. By isotropic orientation expectation, `E[dist_c | δ²] = (δ²/D) tr(P_c)`;
   per-class `tr(P_c) ≥ D` with equality iff `R_c = I`, and dispersion arises
   from anisotropic correlation structure induced by independent nonlinear
   transport compositions (9 hops P0 / 19 hops P3 per label space).
3. All five C015 children failed on a small, interspersed set of per-task
   `argmin` flips rather than aggregate metrics; C043/C044 moved training
   dynamics/state and regressed the thin coverage set further.
4. Only `self.covs_inverted` (not `covs_inverted_readout`, not `class_ca_states`)
   is read by `bicyc.Appr.eval`; C046 targets it and touches nothing else.

## D. Local verification performed (Worker, engineering only)

- AST parse of the three changed Python sources and the new test file: OK.
- Unit-test contract mirrors `research_spec.md` §5 including direct calls to
  the real `bicyc.Appr.eval` verifying that equalized precisions change
  canonical predictions and an MRO assertion that `super(lebt_mod.Appr,
  self).eval` resolves to `bicyc.Appr.eval`.
- Server CPU results stored in
  `D:/Desktop/H6 generalization/_evidence_evolve_C045_01_30d8f17f/` (new
  candidate-specific test module, AST, targeted regressions). No formal
  training, no GPU, no Worker push.
