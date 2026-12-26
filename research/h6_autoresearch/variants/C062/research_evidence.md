# C062 — Research evidence: source locations, history, data, activation contract

Every claim is tied to a source location, a historical candidate ID, an Evidence path, a
unit-test assertion, or an explicit "not claimed" note. Line numbers refer to the
post-change files in `variant_worktrees[1]` (worktree `evolve_C061_01_6e01556d_v2_g1`).

## 1. Source facts (H6-AR parent C015 `7dfec3241f23`, base `d7dbe41f`)

| Fact | Source | Line |
|---|---|---|
| Canonical H6-AR training passes `--normalize` (readout is L2-normalised) | `fsccl74/run_h6_reset.py` | 432 `"--normalize"` |
| `is_normalization = bool(normalize)` | `src/approach/bicyc.py` | 168 |
| Canonical readout compares L2-normalised features to L2-normalised stored means | `src/approach/bicyc.py` | 699–700 `diff = F.normalize(features...) - F.normalize(self.means...)` |
| Old-space routing basis built from raw stored class means (`appr.means[:n_old]`) | `src/approach/lebt_controller.py` | 829 `_disc = _hooks.discriminative_old_basis(_centres, covs=_covs)` (after `_centres = appr.means[:n_old]`, line 817) |
| `whitened_centers_fisher` with `grad_z=None` falls to class-centre scatter `zc^T zc / B` | `src/approach/h6_invariant_ops.py` | 745 (parent) / 743–758 (C062 branch) |
| `U_old`, `e_old`, `v_old`, `ca_old`, `ov_old`, `core/bridge`, `M_D`, `P_D`, `W_cyc` computed from U_old | `src/approach/lebt_controller.py` | 866–1060 |
| Frozen base config hash | `src/approach/glia61/config.py` `FROZEN_H6_EFF` | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |

## 2. C062 mechanism path (source → activation site)

| Step | Source | Line | Role |
|---|---|---|---|
| Flag declared | `src/approach/h6_invariant_ops.py` | 158 `H6InvariantConfig.use_normalized_center_basis: bool = False` | legacy default off |
| Flag enabled | `src/approach/glia61/config.py` | 362 `H6-AR` entry `use_normalized_center_basis=True` | H6-AR only |
| Normalisation of centres | `src/approach/h6_invariant_ops.py` | 751–753 `zf = F.normalize(zf, p=2, dim=-1, eps=1e-8); zc = zf - mean; scatter = zc^T zc / B` | the single mechanistic change |
| Geometry tag | `src/approach/lebt_controller.py` | 831–832 `old_basis_geometry = "normalized_center_scatter"` | record |
| Telemetry compute | same | 872–891 (`_c062_on`, `_c062_norm_cv`, `_c062_basis_overlap`) | per-boundary diagnostics |
| Telemetry record | same | 1186–1188 in `self.records.append` | `c062_*` |
| Telemetry copy-out | same | 2339–2340 `glial_diag` key tuple | JSONL `lebt_s0.jsonl` |

## 3. Historical candidate / evidence references (novelty boundary)

* Parent C015 (`7dfec3241f23`; `verify/7dfec3241f23/result.json`; `knowledge_archive/C015.md`):
  10ep P0 +1.44/+0.469/+1.73, coverage 8/10 (`[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`);
  P3 +1.94/+0.909/+0.74, coverage 16/20 (`[2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]`);
  30ep failed (P0 5/10, P3 13/20, P0 `d_F_last` −0.43).
* Canonical gap decomposition (C058/C059 archive vs B0 seed0): 10ep P0 mean `dtaw` +2.35 /
  `dgap` −0.91; 10ep P3 `dtaw` +3.98 / `dgap` −2.04 (t8 dtaw +13.6, dgap −14.4; t19 +11.0 /
  −13.6); 30ep P3 t1..t5 `dtaw` [−0.2,0.0,+2.2,−0.6,−0.6] and `dgap` [−3.2,−4.0,−2.4,−1.4,−1.0].
* Related old-basis / mask candidates (all failed 10ep, do-not-repeat family): C007, C012
  (P0 4/10, P3 8/20), C017 (P0 7/10, P3 15/20), C022 (P0 9/10, P3 15/20), C049 (P0 7/10,
  P3 13/20), C050 (P0 5/10, P3 10/20), C010 (P0 7/10, P3 16/20).
* Their mechanisms: C007/C012 whitened `S_b` by within-class covariance `S_w`; C017
  aligned bases across boundaries via a transport map; C022 replaced the mask statistic on
  returned columns by raw-feature SNR; C049 rescored `ca_old/ov_old` by Fisher Rayleigh
  quotients; C050 swapped the D-map branch polarity; C010 attenuated `M_A` by `ov_new`.
  None normalised the stored class centres; none removed radial norm heterogeneity from
  `S_b`. C062's distinguishing property is exact invariance to per-class positive
  rescaling of the class means (unit test) — a property no prior candidate claimed.

## 4. Unit-test evidence (local, Python 3.12, torch 2.15 cpu)

`PYTHONPATH=src;tests python -m unittest -v test_h6_c062_normalized_center_basis`
-> 6 tests, OK:

1. `test_flag_is_h6ar_only_and_frozen_base_is_untouched`: legacy default off; H6-AR on;
   `FROZEN_H6_EFF` hash `2d93f81d…a1b287` unchanged.
2. `test_normalized_basis_is_the_unit_sphere_scatter_eigenbasis`: `U_old` equals the
   eigenbasis of the scatter of `F.normalize(means)` to `<1e-4` alignment; orthonormal to
   `<1e-4`; `e_old` sums to 1 with support in `[2, 12]`; `c062_mean_norm_cv > 0.05`;
   overlap in `[0, 1]`.
3. `test_per_class_positive_rescale_invariance`: rescaling stored means per class by
   `exp(1.1 N(0,1))` leaves the C062 basis unchanged (`alignment >= 1 - 1e-4`) while the
   parent raw-scatter basis changes (`alignment < 1 - 1e-4`).
4. `test_parent_raw_scatter_parity_when_off`: flag off reproduces the raw Euclidean
   scatter eigenbasis to `<1e-4`; geometry tag `whitened_centers_fisher`; c062 fields None.
5. `test_pd_spectrum_bounds_hold_on_both_paths`: `P_D` symmetric, eigenvalues in
   `[0.15 - 1e-5, 1 + 1e-5]`, `M_D in [0.15, 1]` on both flag off/on.
6. `test_glial_diag_exposes_c062_telemetry`: `glial_diag(5)` carries
   `c062_normalized_center_basis`, `c062_mean_norm_cv`,
   `c062_norm_vs_raw_basis_overlap`, `old_basis_geometry`, `P_D_trace`.

Note: a first local fixture with `n_old = 12 < S = 16` produced rank-deficient scatter
(arbitrary null-space eigenvectors, alignment ~0.93); the test fixture uses `n_old = 24 > S`
(full-rank scatter) so the identity is exact. This was a test-fixture issue, not a code
change. Server CPU verification: `_evidence_evolve_C061_01_6e01556d/server_test_C062_final.json`.

## 5. Not claimed

* No accuracy claim from CPU tests; only identity, invariance, bounds, wiring, parity.
* No formal Gate result (Controller owns experiments).
* No claim about the effect on A-map/readout paths (C062 touches only U_old-derived state).
