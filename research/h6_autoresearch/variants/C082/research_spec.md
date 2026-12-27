# C082 — GBLS: Gauge-Balanced LEBT Sufficient Statistics

- **candidate_id**: C082 (variant_key B, `variant_worktrees[1]`)
- **base**: `226504551a66a13a5be7e7f1709863e6ad8cad02` (C074 TTFC + harness sync; parent lineage C015 → C074)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **lane**: B (assigned clue `a_map_continuity` non-binding; hypothesis derived from source + boundary state math, §0)

## 0. Starting point (raw observation + source)

The evolve task's failure context is C076 (VMMP) at 30ep (P0 d_F_last −0.35, P0 coverage 7/10;
P3 18/20) and sibling C075 (BTWA) at 10ep (P3 coverage 15/20).  The C074 lineage keeps failing
narrowly on retention/coverage at 30ep while its 200ep run shows the opposite (strong F_last
+5.19 on P3, but late-chain acquisition collapse).  Both directions share one state-side fact
that no candidate has touched: **the stored per-class covariances are re-scaled at every
boundary transport and their scale is not re-balanced before the cross-class statistics are
formed.**

Source path: at every boundary `_adapt_routed` maps the QMC cloud `X_c = mu_c + Z L_cᵀ` through
`A_g` and writes `Sigma_c' = Cov(A_g(X_c))`.  The trace therefore follows the local Jacobian of
`A_g` at each hop (measured ~1.09–1.10× per LEBT hop, C069 archive).  A class born at task `s`
has been transported `t−s` times at task `t`, so by `t=15` on P3 the oldest classes carry a
covariance gauge ≈ 1.1¹⁵ ≈ 4.2× that of newborn classes.

The readout is gauge-free (`norm_cov` divides each covariance by its own diagonal), so this
drift is invisible there.  But the **active** LEBT/APG statistics that average covariances
*across classes* use the raw matrices:

1. `lebt_controller.build` line 794: `Sig = appr.covs_raw[:n_old].mean(0)` → trace-normalised
   `Sig_n` → `C_slow` (EMA, tau=0.5) → `v_old = diag(U_oldᵀ C_slow U_old)`,
   `v_new = diag(U_newᵀ C_slow U_new)` → `ca_old/ca_new`, `ov_old/ov_new` → `M_A`, `M_D`,
   `P_A`, `P_D`, `W_cyc`, `W_cyc_new`.  Every LEBT mask is a function of this mean covariance.
2. `bicyc_lebt_apg._install_apg_support_prior` → `apg_support_confidence(self.means,
   self.covs, self._apg_old_q)`: `b_j = mean_c (q_jᵀ(mu_c−mu_bar))²`,
   `w_j = mean_c q_jᵀ Sigma_c q_j`, `c_j = b_j/(b_j+w_j)`; `pold_w = c_j/max c`.

A class whose gauge grew ~4× contributes ~4× the weight of a newborn class to each of these
averages, so as boundaries accumulate the routing geometry (mask profiles, support confidence)
is increasingly dictated by the oldest classes' (inflated) covariance scale rather than by a
class-balanced view of stored memory.

Scope fact (verified on the base tree): H6-AR's active `build()` calls
`discriminative_old_basis(centres, covs=...)` → `build_full_discriminative_basis` with
`grad_z=None`, which falls to the class-centre scatter `zcᵀzc/B`; the
`whitened_centers_fisher_basis` helper is NOT on the active build path (it is only reached via
`extract_subspace_and_weights`).  GBLS therefore targets exactly the two active cross-class
covariance averages above and does not claim any whitening-matrix effect.

## 1. Hypothesis

**Problem.** Boundary transport introduces a per-class covariance *gauge* (trace factor) that
grows with the number of hops a class has survived.  Cross-class covariance averages in the
LEBT/APG state are therefore age-biased: old classes dominate the slow-Ca operator and the
within-class term of the support confidence even though the readout treats all classes
gauge-free.

**Hypothesis (falsifiable).** Replacing each class covariance by its unit-mean-diagonal shape
inside those two cross-class averages,

```
Sigma~_c = Sigma_c / (tr(Sigma_c)/S)     (tr Sigma~_c = S)
S_w^bal  = mean_c Sigma~_c  (slow-Ca Sig)      and      w_j^bal = mean_c q_jᵀ Sigma~_c q_j
```

removes the age bias: the slow-Ca direction / consolidation / overlap profiles and the support
confidence become representative of the stored class shapes rather than of the oldest classes.
The map is parameter-free and exact: if all classes share the same gauge every downstream
quantity is invariant (common-scale invariance of the trace-normalised `Sig_n`/`C_slow`, and of
`c_j = b_j/(b_j+w_j)`), while under heterogeneous gauges the cross-class weighting becomes
uniform.  Stored means/covs/covs_raw, the readout, the mask definitions and the training loss
are untouched.

**Why it is protocol-generic.**  The normalization uses only each class's own covariance trace
and the fixed feature dimension `S`; no task index, class count, protocol literal, dataset
constant or future information enters.  P0 (5 LEBT-active boundaries) and P3 (15) run the same
rule; P3's longer chain simply accumulates more gauge spread (the regime where the mechanism
bites hardest).

## 2. Mathematical derivation

Let `Sigma_c` (c=1..C) be stored covariances, `g_c = tr(Sigma_c)/S > 0` the per-class gauge,
`Sigma~_c = Sigma_c / g_c`.

- **Gauge equivariance of the raw average**: for `Sigma_c = g_c Sigma_c^0`,
  `mean_c Sigma_c = mean_c g_c Sigma_c^0`, i.e. weights `g_c`; `mean_c Sigma~_c = mean_c Sigma_c^0`
  (uniform weights).  The relative influence of class c is `g_c / mean g` instead of 1.
- **Common-gauge effect**: if `Sigma_c = g Sigma_c^0` for all c, the raw within-term is
  `w_j = g w_j^0` and `c_j = b_j/(b_j + g w_j^0)`; the slow-Ca path is invariant to `g` because
  `Sig` is trace-normalised (`Sig/tr(Sig)`), while the support confidence is the one field where
  the absolute gauge enters.  GBLS replaces `g w_j^0` by the shape dispersion `w_j^0`.
- **Fisher-ratio decomposition**: `c_j = b_j/(b_j + w_j)` with `b_j` a between-class mean
  scatter (gauge-free) and `w_j` the mean within-class variance.  With heterogeneous `g_c`,
  `w_j = mean_c g_c (q_jᵀ Sigma_c^0 q_j)` (a `g_c`-weighted average); with GBLS,
  `w_j^bal = mean_c q_jᵀ Sigma_c^0 q_j` (uniform).
- **Slow-Ca spectrum**: `v_old = diag(U_oldᵀ C_slow U_old)` and `v_new = diag(U_newᵀ C_slow U_new)`
  are functions of the direction of `C_slow`; `consolidation` thresholds the *relative* energy
  profile (sum-normalised), so a biased direction changes `ca`, `ov`, `M_A`, `M_D` (the mask
  spectra) — the routing protection pattern follows the biased covariance structure.
- **Exactness**: with `Sigma_c = g_c Sigma_c^0` and `g_c` arbitrary, the balanced average is
  exactly `mean_c Sigma_c^0`; gauge-normalisation is a no-op iff all `g_c` are equal.

No new parameter, no data, no labels, no task index.

## 3. Mechanism path and code mapping

- `src/approach/h6_c082_gbls.py` (new): `flag_enabled(cfg)` (flag
  `use_gauge_balanced_lebt_stats`, H6-AR only; `GLIA_H6_GBLS=0` kill switch),
  `gauge_normalize_covs(covs)`, `gauge_balanced_mean_cov(covs)`, `gauge_cv(covs)`,
  `sw_relative_change(covs)`, `subspace_overlap(U_a, U_b, rank)` (telemetry helpers).
- `src/approach/h6_invariant_ops.py`: appended-last config field
  `use_gauge_balanced_lebt_stats: bool = False`; `apg_support_confidence(..., gauge_normalize=False)`
  normalises `cov_sym` per class before the `within` average when set (default keeps parent
  arithmetic bit-for-bit).
- `src/approach/glia61/config.py`: `use_gauge_balanced_lebt_stats=True` on H6-AR only.
- `src/approach/lebt_controller.py`: in `build()`, `Sig = gauge_balanced_mean_cov(covs_raw[:n_old])`
  when the flag is on (else the parent `.mean(0)`); counter `_gbls_sig_applied`.
- `src/approach/bicyc_lebt_apg.py`: `_install_apg_support_prior` passes
  `gauge_normalize=_gbls_on` to `apg_support_confidence` and increments `_g082_conf_calls`;
  `post_train_process` emits one `h6_c082_gbls` record per stage via `_apg_emit`
  (`gbls_active`, `gbls_classes`, `gbls_gauge_cv`, `gbls_sw_delta_rel`,
  `gbls_conf_site_calls`, `gbls_slow_ca_site_calls`, `gbls_sites_total`).
- Deliberately untouched: stored `means`/`covs`/`covs_raw`, readout & `covs_inverted`, masks,
  losses, optimizer, transport, APG operator; `amap_separability_loss`'s `sw = mean_c tr(Sigma_c)`
  (a scalar mean — per-class gauge normalisation is a mathematical no-op on a mean of scalars).

## 4. Invariants

- Flag off: every site is the parent arithmetic bit-for-bit (`apg_support_confidence` default
  `gauge_normalize=False`; `lebt_controller.build` takes the `.mean(0)` branch).
- Gauge-normalisation is exact and common-scale equivariant
  (`gauge_normalize_covs(c·Sigma) == gauge_normalize_covs(Sigma)` for `c>0`).
- `gauge_balanced_mean_cov(g_c Sigma_c) == gauge_balanced_mean_cov(Sigma_c)` for any positive
  per-class gauges (verified).
- The stored state tensors are read-only in both sites; no RNG, no data, no state mutation.
- The active H6-AR basis (class-centre scatter, `grad_z=None`) is covariance-free and is not
  modified by this candidate (verified by test).

## 5. Verification Contract

- V1 flag only on H6-AR; env kill switch `GLIA_H6_GBLS=0`.
- V2 `gauge_normalize_covs`: per-class mean diagonal → 1; null under common and per-class
  rescaling; shape/device preserved; rejects non-3D.
- V3 `gauge_balanced_mean_cov` equals the explicit mean of normalised covariances and is
  invariant to per-class gauges while the raw mean is not.
- V4 the H6-AR active build basis (`build_full_discriminative_basis`, `grad_z=None`) is
  unaffected by the flag and by covariance gauges (documents the source fact).
- V5 `apg_support_confidence(gauge_normalize=True)` equals the manual normalised-confidence;
  default arg bit-identical to parent; heterogeneous gauges change the confidence.
- V6 `gauge_cv`, `sw_relative_change`, `subspace_overlap` exact on constructed inputs.
- V7 `_install_apg_support_prior` integration on a fake Appr: flag on passes the normalised
  covariance into the confidence (matches manual), increments `_g082_conf_calls`, flag off
  leaves parent confidence and counter 0.
- V8 source wiring (ops / lebt_controller / bicyc_lebt_apg / config).

Server CPU verification: see `research_evidence.md` / bundle `verification_plan`.

## 6. Predicted effects

- **P0 (5 LEBT-active boundaries, 10 classes/task)**: the heterogeneous-gauge bias is mild at
  5 boundaries (oldest class gauge ~1.1⁵ ≈ 1.6× newborn), so the expected effect is small but
  should be in the direction of a class-balanced Fisher/slow-Ca geometry and confidence:
  stabilise the routing protection profile, avoid over-protecting the oldest classes' variance
  directions; expected gain on mid/late retention cells (P0 t5..t9) and no loss on early ones.
- **P3 (15 LEBT-active boundaries, 5 classes/task)**: the gauge spread reaches ~4×, so the
  slow-Ca direction and support confidence are most biased here; balancing them should make
  the mask profiles track the actual class shapes and reduce the late-chain misallocation
  (P3 t10..t19), the region that fails coverage at 200ep.
- **Long horizon (200ep)**: gauge spread grows with the number of boundaries and with the
  transport step size (more training per task → larger `A_g` Jacobian); the gauge-normalised
  statistics stay well-defined at any horizon (exact scaling), so the effect should not decay
  with budget or epoch count.

## 7. Falsification conditions

1. **Inert**: `gbls_gauge_cv` ~ 0 at stage ends (no covariance gauge spread), or
   `gbls_sw_delta_rel` ~ 0 at every LEBT boundary (balanced mean == raw mean), or
   `gbls_sites_total` not increasing.
2. **Active but non-binding**: `gbls_gauge_cv > 0` and non-zero `gbls_sw_delta_rel` with
   counter increments at every routed task, yet any six P0/P3 signed deltas ≤ 0 or coverage
   < 8/10 (P0) / < 16/20 (P3).
3. **Wrong direction**: the balanced slow-Ca/confidence degrades retention or thin cells
   relative to the C074/C076 base with active telemetry.
4. **Harmful / crash**: non-finite statistics or exceptions (all sites fail closed to parent
   arithmetic via `flag_enabled` and are covered by getattr/text guards).

## 8. Experimental plan (Controller-owned)

- 10ep seed0 screen (P0/P3) → 30ep seed0 confirmation → 200ep seeds [0,1] only if passed;
  `v3_strict`: six signed deltas > 0 and terminal coverage ≥ 8/10, ≥ 16/20; single-seed
  evidence labelled `single_seed`.
- Read first: per-stage `h6_c082_gbls` records (`gbls_gauge_cv`, `gbls_sw_delta_rel`,
  `gbls_sites_total`, `gbls_conf_site_calls`, `gbls_slow_ca_site_calls`); then C015-style
  support-confidence counters (support_conf_mean/min/max) and per-task diag/terminal deltas.
- Stop rule: on any failed gate record as failed candidate; no Worker-side changes.
