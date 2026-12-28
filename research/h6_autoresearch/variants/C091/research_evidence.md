# C091 — FSOR: evidence register

All references are read-only evidence from the local lifecycle snapshot
(`ms_b5429e9ed8e6dd2e`, frontier `19d60fde225fe4b0009513a8ce87f6f8372ba0eb05251ed938fc463be89c2c4a`,
`stale=false`), the local evidence tree and the base `eb04bccd` source
(identical `src/approach` to parent C074 `3e2b5361`).

## 1. Source locations (base `eb04bccd`)

| Concern | File | Lines (base) | Fact |
|---|---|---|---|
| D-router mask build | `src/approach/lebt_controller.py` | 995–1031 (`build`) | `ov_old = self._overlap(e_cur_old, e_old, ...)`; `ov_new = self._overlap(e_cur_new, v_new/v_new.sum(), ...)`; `core = ca_old*(1-ov_old)`, `bridge = ca_old*ov_old`; `M_D = floor_D + (1-floor_D)*core + bridge_D*bridge`; `P_D = (U_old*M_D)@U_old.T` |
| overlap formula | `src/approach/lebt_controller.py` | 753–760 (`_overlap`) | `sigmoid((log(e_cur.clamp_min(1e-12)) - log(e_ref.clamp_min(1e-12)))/width)` |
| truncated energy profile | `src/approach/h6_invariant_ops.py` | 745–763 (`build_full_discriminative_basis`) | `energy = zeros(D); energy[:k_eff] = w; energy /= energy.sum()`; `k_eff = clip(round(PR), min_rank, max_rank)` with H6-AR `max_rank=12` |
| H6-AR config | `src/approach/glia61/config.py` | 354–362 | `use_adaptive_rank=True, min_rank=2, max_rank=12, use_soft_spectral_mask=True` |
| D map wrap | `src/approach/lebt_controller.py` | 433–447 (`LEBTSpectralTransport`) | `D_g(x) = x + (D(x)-x)P` per-mode mixing |
| A-side full-support ref | `src/approach/lebt_controller.py` | 996 | `ov_new` already uses `v_new / v_new.sum()` |
| telemetry channel | `src/approach/bicyc_lebt_apg.py` | 213–249 (`pre_train_process`), `_apg_emit` | apg JSONL records aggregated into `diag_counts` |
| mechanism evidence rule | `tools/autoresearch/h6_rules.py` | `evaluate_mechanism_evidence` | `activation_counts ⊆ {pgq,pgq_eval,lebt,apg}`; `effect_counters` dict or `{}` |

## 2. Raw observations (own diagnostic, 10ep seed0)

C074 vs B0-H6WEIGHT terminal deltas (tag, from `evidence/C074/10ep/per_seed`):

- P0: `[+4.2, +0.9, +3.4, +1.6, +3.7, −0.4, +6.5, +0.5, +1.2, −1.7]` cov 8/10
- P3: `[+1.0, +2.0, +1.0, +1.6, +5.2, +0.6, +7.2, +2.0, −0.8, +3.8, +1.0,
  0.0, +8.6, −2.6, −1.0, +0.6, +3.2, +1.0, +4.2, −3.0]` cov 16/20

`acc_taw` (task-aware) terminal deltas (server fetch, read-only):

- P0: `[+0.6, +1.4, +3.8, +3.0, +5.5, +0.8, +3.5, +2.2, +2.9, 0.0]`
- P3: `[−0.6, +3.0, +1.2, +5.6, +1.6, +7.8, +0.2, +5.2, +13.6, +4.6, +4.8,
  +9.0, +3.0, 0.0, +2.6, +2.4, +2.6, +2.0, +2.2, +12.0]`

Cross-task absorption `taw − tag` difference (candidate − B0, pp):
P0 terminal `[−3.6, +0.5, +0.4, +1.4, +1.8, +1.2, −3.0, +1.7, +1.7, +1.7]`;
P3 terminal `[−1.6, +1.0, +0.2, +4.0, −3.6, +7.2, −7.0, +3.2, +14.4, +0.8,
+3.8, +9.0, −5.6, +2.6, +3.6, +1.8, −0.6, +1.0, −2.0, +15.0]`.
Thin cells: P3 t19 +15.0pp, P3 t8 +14.4pp, P3 t14 +3.6pp, P3 t13 +2.6pp;
P0 t9 +1.7pp.  Candidate `taw` is ≥ B0 on these cells (t19 +12.0, t8 +13.6,
t14 +2.6, t13 0.0, P0 t9 0.0): the deficit is old-prototype absorption.

## 3. Saturation arithmetic (why `ov_old` collapses)

For `e_old_j = 0` (≥ 52 of 64 modes): `log(clamp(e_old_j,1e-12)) = −27.63`;
`e_cur_old_j ≥ 1e-3` typically (`log ≥ −6.9`) → argument ≥ 20.7 → `sigmoid ≥
1 − 1e−9`.  Hence `core = ca_old·(1−ov_old) = 0`, `bridge = ca_old`,
`M_D = 0.15 + 0.55·ca_old` instead of `0.15 + 0.85·ca_old`.  Test V2 proves
the saturation on synthetic truncated profiles; the delta identity
`M_D' − M_D = 0.30·ca_old·(ov_old − ov')` is verified in V4.

## 4. Historical family and distinction

- C049 (FMRP) — replaced ca/ov statistics by Fisher Rayleigh quotients; P0
  7/10, P3 13/20; distinct (FSOR keeps `ca_old`/`C_slow`/basis).
- C010 — overlap-aware A-map mask on `M_A`; FSOR is D-side reference support.
- C061 — `U_new := U_old`; C062 — angular `S_b`; C083 — `P_D` bypass release
  on online subspace; C081 — `P_D`-metric anchor; C045/C047/C050 — anchor
  gradient edits; none changed `ov_old`'s reference support.
- C082/C085 (GBLS) — gauge-balanced `Sig` and support-confidence within term;
  passed 10ep (8/10, 16/20), failed 30ep identically to parent; distinct
  object (cross-class covariance average vs per-mode overlap reference).

## 5. Telemetry contract

`h6_c091_fsor` record (apg JSONL via `_apg_emit`, one per LEBT-active
boundary): `c091_fsor_active=1`, `c091_ov_ref_saturated_frac`,
`c091_ov_before_mean`, `c091_ov_after_mean`, `c091_ov_changed_frac`,
`c091_core_mass_before/after`, `c091_bridge_mass_before/after`,
`c091_md_mean_before/after`, `c091_md_delta_mean`, `c091_md_delta_max`.
`activation_counts = ["apg"]`, `effect_counters = {}`.

## 6. Falsifiers

- Inert: `c091_ov_changed_frac == 0` or `c091_md_delta_mean == 0` everywhere.
- Active but non-binding: active telemetry yet any six P0/P3 10ep signed
  delta ≤ 0 or coverage < 8/10 (P0) / < 16/20 (P3).
- Wrong direction: absorption not reduced / coverage below parent profile.
- Harmful: aggregate regression vs parent with active telemetry.
