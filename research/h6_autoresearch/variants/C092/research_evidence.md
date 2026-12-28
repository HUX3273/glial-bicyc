# C092 — CMG: evidence register

All references are read-only evidence from the local lifecycle snapshot
(`ms_b5429e9ed8e6dd2e`, frontier `19d60fde225fe4b0009513a8ce87f6f8372ba0eb05251ed938fc463be89c2c4a`,
`stale=false`), the local evidence tree and the base `eb04bccd` source
(identical `src/approach` to parent C074 `3e2b5361`).

## 1. Source locations (base `eb04bccd`)

| Concern | File | Lines (base) | Fact |
|---|---|---|---|
| canonical readout | `src/approach/bicyc.py` | 682–742 (`Appr.eval`) | `diff = normalize(features) − normalize(means)`, `dist = diff^T covs_inverted diff`, `argmin`; TTFC two-view mean when C074 flag on |
| readout metric | `src/approach/bicyc.py` | 359–366 (`train_loop`) | `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))` |
| backbone loop | `src/approach/bicyc_apg.py` | 815–1102 (`train_backbone`) | `targets` local `[0, n_new)`; `distill_bidirectional(t, cls_loss, features_kd, ...)`; `features` raw tensor attached |
| KD routed path | `src/approach/bicyc_lebt.py` | 1024–1224 (`_distill_routed`) | `z_new = features`; `L_new2old = MSE(D_g(z_new), z_old)`; `D_g = x + (D(x)-x)P_D` |
| hook order | `src/approach/incremental_learning.py` | 53–57 (`train`) | `pre_train_process` → `train_loop` → `post_train_process` |
| telemetry | `src/approach/bicyc_lebt_apg.py` | 420–520 (`post_train_process`), `_apg_emit` | apg JSONL records aggregated into `diag_counts` |
| margin precedent (different object) | `src/approach/h6_margin.py` | R351 | adapter-objective decision margin on old-Gaussian support, default-off diagnostic |
| mechanism evidence rule | `tools/autoresearch/h6_rules.py` | `evaluate_mechanism_evidence` | `activation_counts ⊆ {pgq,pgq_eval,lebt,apg}` |

## 2. Raw observations (own diagnostic, 10ep seed0)

C074 vs B0-H6WEIGHT terminal deltas (tag):
- P0: `[+4.2, +0.9, +3.4, +1.6, +3.7, −0.4, +6.5, +0.5, +1.2, −1.7]` cov 8/10
- P3: `[+1.0, +2.0, +1.0, +1.6, +5.2, +0.6, +7.2, +2.0, −0.8, +3.8, +1.0,
  0.0, +8.6, −2.6, −1.0, +0.6, +3.2, +1.0, +4.2, −3.0]` cov 16/20

`acc_taw` terminal deltas (server fetch, read-only):
- P0: `[+0.6, +1.4, +3.8, +3.0, +5.5, +0.8, +3.5, +2.2, +2.9, 0.0]`
- P3: `[−0.6, +3.0, +1.2, +5.6, +1.6, +7.8, +0.2, +5.2, +13.6, +4.6, +4.8,
  +9.0, +3.0, 0.0, +2.6, +2.4, +2.6, +2.0, +2.2, +12.0]`

`taw − tag` absorption difference (candidate − B0, pp), terminal:
- P0: `[−3.6, +0.5, +0.4, +1.4, +1.8, +1.2, −3.0, +1.7, +1.7, +1.7]`
- P3: `[−1.6, +1.0, +0.2, +4.0, −3.6, +7.2, −7.0, +3.2, +14.4, +0.8, +3.8,
  +9.0, −5.6, +2.6, +3.6, +1.8, −0.6, +1.0, −2.0, +15.0]`
Thin cells: P3 t19 +15.0, t8 +14.4, t14 +3.6, t13 +2.6; P0 t9 +1.7.
Candidate `taw` ≥ B0 on those cells (t19 +12.0, t8 +13.6, t14 +2.6, t13 0.0,
P0 t9 0.0).

## 3. Historical family and distinction

- C041 XPAS: angular softmax over all old prototypes (cosine, no precision,
  no own anchor); failed P0 7/10, P3 15/20.  CMG: hinge on nearest old
  prototype only, in the canonical normalized-Mahalanobis readout geometry,
  with a detached own-class running centroid under mean old precision.
- C051 SRWA: per-sample reweighting of `L_new2old` by old-support cosine;
  passed 10ep, failed 30ep.  No new term, no positive anchor, Euclidean.
- C083 DSR / C081 SPMA / C045 / C047 / C050: edit the D-anchor formula or
  `P_D`; CMG leaves both untouched and adds a term on the raw feature tensor.
- C087–C089: edit the APG CE-channel operator; CMG does not touch the operator.
- R351 h6_margin: adapter refit margin on old Gaussian support (default-off
  diagnostic, different loss site and object).

## 4. Telemetry contract

`h6_c092_cmg` record (apg JSONL via `_apg_emit`, one per LEBT-active task):
`c092_cmg_active=1`, `c092_cmg_batches`, `c092_cmg_samples`,
`c092_cmg_violations`, `c092_cmg_hinge_sum`, `c092_cmg_d_own_sum`,
`c092_cmg_d_old_min_sum`, `c092_cmg_violation_frac`, `c092_cmg_hinge_mean`,
`c092_cmg_d_own_mean`, `c092_cmg_d_old_min_mean`.
`activation_counts = ["apg"]`, `effect_counters = {}`.

## 5. Falsifiers

- Inert: `c092_cmg_violation_frac == 0` (or hook never active) on all
  LEBT-active tasks.
- Active but non-binding: active telemetry yet any six P0/P3 10ep signed
  delta ≤ 0 or coverage < 8/10 (P0) / < 16/20 (P3).
- Wrong direction: absorption not reduced, thin cells regress, or coverage
  below parent profile.
- Harmful: aggregate regression with active telemetry.
