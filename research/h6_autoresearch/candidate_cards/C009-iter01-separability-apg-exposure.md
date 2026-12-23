<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"Gating the APG old-class gradient-suppression operator by the relative loss of stored old-class Fisher separability (rather than raw A-map mean displacement), with a bounded gain in [0.5,1], preserves final accuracy A_last/A_inc at 200ep while retaining the old-class retention benefit observed in C008, without protocol-specific tuning.","activation_counts":["apg","lebt"],"effect_counters":{"apg":1},"falsifier":"If h6_apg_separability records are absent or sep_loss==0 / exposure_gain==1 on every cell (empty op), or 10ep seed0 has no positive signed delta, or 30ep seed0 P0 terminal coverage <50% or fewer than 4 of 6 signed deltas positive, or 200ep two-seed final acceptance has any of the six mean deltas <=0, the hypothesis is falsified. Mechanism-specific counters are h6_apg_separability records in apg_s0.jsonl (sep_loss, exposure_gain, apg_old_proj_eff, exposure_events)."} -->

# C009 — Separability-gated APG old-class readout exposure

- **Parent:** `ef8aefd15798` (C007: whitened Fisher LEBT basis; best 10ep checkpoint and development parent)
- **Direction:** F — new source-grounded mechanism (readout-relevant APG exposure / A-map interaction)
- **Observed bottleneck:** C008 (direction E, raw A-map displacement gating) passed 10ep and 30ep and dramatically improved `F_last` at 200ep (`P0 +1.045`, `P3 +5.800`, consistent on both seeds), but failed 200ep final acceptance because `A_last`/`A_inc` regressed on both protocols (`P0 -1.475/-0.254`, `P3 -0.720/-0.893`). The postmortem concludes that monotonic relaxation of old-class protection by raw displacement is too aggressive on long chains and that APG exposure should be bounded and driven by a readout-relevant geometric quantity.

## Scientific hypothesis

Raw mean displacement `d/σ` grows monotonically with the number of A-map hops, so C008's gain `g = 1/(1+d/σ)` decays without a floor over long chains: old-class gradient suppression is relaxed too far, trading `A_last`/`A_inc` for `F_last`. What matters for final accuracy is not mean displacement per se but whether the A-map **preserves old-class discriminability relative to old-class spread**. If the A-map translates old classes rigidly or expands their separation, old-class protection should stay at the full frozen strength; only a genuine collapse of class separability relative to within-class spread warrants relaxing it.

## Mathematical derivation

From stored old-class sufficient statistics `(μ_c, Σ_c)` before transport and transported means `μ'_c`, define between-class and within-class trace energies

`tr(S_b) = (1/C) Σ_c ||μ_c - μ̄||²`, `tr(S_w) = (1/C) Σ_c tr(Σ_c)`,
`tr(S_b') = (1/C) Σ_c ||μ'_c - μ̄'||²`,

and the Fisher separability ratio `r = tr(S_b) / (tr(S_b) + tr(S_w) + ε)` (likewise `r'` with `S_b'`). The bounded separability loss is

`ℓ = clip(1 - r'/r, 0, 1) ∈ [0, 1]`,

and the APG old-class protection gain is

`g = 1 / (1 + c·ℓ)`, `c = 1.0` (protocol-generic) ⇒ `g ∈ [0.5, 1]`.

The effective operator is `P_old(g) = I - (apg_old_proj · g) · Q Qᵀ` (blended at frozen `apg_old_mix`). Properties: rigid translation or isotropic expansion of class separation gives `ℓ = 0`, `g = 1` (bit-identical to C007); total collapse gives `ℓ = 1`, `g = 0.5` (natural floor, no ad-hoc clamp); `P` stays symmetric with eigenvalues in `[0, 1]`. Only stored sufficient statistics are used — no task index, protocol label, future information, replay or held-out data.

## Mechanism design

- `src/approach/h6_invariant_ops.py`: add `amap_separability_loss(old_means, new_means, old_covs)` and `H6InvariantHooks.amap_apg_separability_gain(loss)`; append inert-by-default config fields `use_amap_separability_apg=False`, `amap_separability_scale=1.0`.
- `src/approach/glia61/config.py`: enable `use_amap_separability_apg=True` for `H6-AR` only.
- `src/approach/bicyc_lebt_apg.py`: compute `ℓ` and `g` once per boundary in `adapt_distributions()`, emit an `h6_apg_separability` record (`sep_loss`, `exposure_gain`, `apg_old_proj_eff`, `exposure_events`) into the APG diagnostic stream, and scale `apg_old_proj` by the cached `g` in `_current_operator()` (default `1.0` before the first boundary).
- `tests/test_h6_c009_separability_apg_exposure.py`: CPU tests for translation invariance, bounded loss, natural gain floor and legacy inertness.

C007's whitened Fisher LEBT basis, QMC-GC quadrature state and native APG configuration are retained unchanged; C008's raw-displacement gating is not inherited (C009 branches from C007, the development parent).

## Predicted effects

- **P0 (10 tasks × 10 classes):** restore 30ep P0 terminal coverage to >= 50% (from C007 4/10) and keep `A_last`/`A_inc` stable through 200ep by retaining at least half of the old-class protection even on long chains.
- **P3 (20 tasks × 5 classes):** preserve C007's positive P3 deltas and 12/20 coverage while avoiding C008's 200ep `A_last`/`A_inc` regression.
- **Long horizon (200ep):** the bounded gain should deliver a positive 2-seed mean delta on all six cells, with `F_last` improvement retained without sacrificing final accuracy.

## Falsification conditions

1. `h6_apg_separability` records absent or `sep_loss == 0` / `exposure_gain == 1` on every cell (empty op).
2. 10ep seed0 has no positive signed delta among the 6 cells.
3. 30ep seed0 P0 terminal coverage < 50%, or fewer than 4 of 6 P0/P3 signed deltas positive, or any catastrophic margin breached.
4. 200ep two-seed final acceptance has any of the six mean signed deltas <= 0.

## Verification plan

Controller runs 10ep seed0 screening on P0/P3 with full evidence sync, then 30ep seed0 confirmation, then 200ep seeds 0+1 final acceptance if both earlier gates pass. Inspect `h6_apg_separability` records in `apg_s0.jsonl` alongside generic `diag_counts` to confirm the new term is active, bounded and non-constant.

## Knowledge contribution

Replaces a monotonically decaying, displacement-based exposure gain with a readout-relevant, bounded Fisher-separability loss; separates "old support moved" from "old-class discrimination degraded" and gives APG protection a principled floor without protocol-specific tuning.

## Research notes

Built on C007 parent `ef8aefd15798` and directly follows C008's 200ep postmortem (appended to `RESEARCH_KNOWLEDGE.md`, synced to `autoresearch-memory@77e4f596`). All conclusions remain single-seed screening/confirmation evidence until 200ep two-seed results exist.
