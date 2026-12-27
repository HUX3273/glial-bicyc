# C074 — TTFC: evidence register

All references are read-only evidence from the local lifecycle snapshot
(`ms_ba92fd95dc839c6e`, frontier `72b91893b07aa2ec0beab5467379f6b91e4829762b7a7b8569f768967ab3aa86`,
`stale=false`), the verified `verify/` result bundles and the local source tree
of base `a54895bb63837afa2679bf15f9859752460f2468` (identical to C015
`7dfec3241f23` for `src/approach`).

## 1. Source locations (base `a54895bb`)

| Concern | File | Lines (base) | Fact |
|---|---|---|---|
| two-view prototype build | `src/approach/bicyc.py` | 548-593 (`create_distributions`) | `class_features` collects `feats = model(images)` AND `feats_flip = model(torch.flip(images, dims=(3,)))`; `mu = class_features.mean(0)`, `cov_raw = torch.cov(class_features.T)` — pooled two-view moments |
| canonical readout | `src/approach/bicyc.py` | 680-714 (`Appr.eval`) | single forward `features = self.model(images)`; normalised Mahalanobis `diff^T covs_inverted diff`; `argmin` over all / task classes |
| canonical eval routing | `fsccl74/run_h6_reset.py` | 81-101 (`patch_eval_official`) | LEBT-active stages evaluate with `bicyc.Appr.eval` |
| readout metric build | `src/approach/bicyc.py` | 359-365 (`train_loop`) | `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))` |
| task-end hook (telemetry) | `src/approach/bicyc_lebt_apg.py` | 419+ (`post_train_process`) | `_apg_emit` writes into `apg_s0.jsonl`; runs after `train_loop` |
| diag counters | `tools/autoresearch/remote_runner.py` | ~313-325 (`diag_counts`) | keys `pgq, pgq_eval, lebt, apg` only |
| mechanism evidence rule | `tools/autoresearch/h6_rules.py` | `evaluate_mechanism_evidence` | `activation_counts` must be a subset of the four keys |

## 2. Historical candidate evidence (canonical 10ep seed0, v3_strict)

| Candidate | P0 (A_last, A_inc, F_last) | P3 (A_last, A_inc, F_last) | coverage P0 / P3 | verdict |
|---|---|---|---|---|
| C015 parent | +1.44, +0.469, +1.73 | +1.94, +0.909, +0.74 | 8/10, 16/20 | STAGE_PASSED |
| C060 VMWB (view-matched birth moments) | +1.37, +0.422, +1.74 | +1.49, +0.855, +0.22 | 7/10, 14/20 | GATE_FAILED |
| C071 LVC (log-volume readout bias) | −11.96, −24.52, +10.03 | −3.21, −11.55, +7.97 | 0/10, 3/20 | GATE_FAILED |
| C072 MCC (centroid-centred readout) | +1.02, +0.468, −0.20 | +1.68, +1.16, −0.91 | 7/10, 15/20 | GATE_FAILED |

C015 terminal per-task deltas (parent 10ep profile):

- P0: `[+3.4, 0.0, +3.2, +1.0, +2.7, −0.3, +5.8, +0.2, +0.4, −2.0]` (deficits t5, t9)
- P3: `[+2.6, +2.4, +1.4, +2.0, +5.2, +0.2, +6.6, +1.6, −0.8, +3.6, +1.2, +0.4, +8.8, −2.0, −2.4, +1.4, +3.0, +1.2, +5.0, −2.6]`

## 3. Why the query-side convention is a distinct (untested) object

- C060 (VMWB) changed the **birth moment estimator** (prototype side:
  `mu* = mean(F0)`, `cov* = 0.5(Cov0+Cov1)`) and left the query single-view;
  its archive states the exact ANOVA decomposition and leaves the query-side
  convention and the residual transform gap as open questions.
- C072 (MCC) subtracted a **global prototype centroid** from both prototypes
  and queries (common-mode compression) — no view convention involved.
- C071 (LVC) added a per-class **additive log-det bias** to the score.
- C043/C046/C054 edited the **metric matrix** `P_c`.
- TTFC changes none of these: `m_c`, `P_c`, `means`, `covs`, `covs_raw`,
  `covs_inverted` are read-only; it changes how the **query feature** is
  scored (mean of the parent quadratic form over the query's two views — the
  same two views `create_distributions` pooled).  No candidate in C001–C072
  scored a query with the flipped view at evaluation time.

## 4. Direct observables (new telemetry contract)

`h6_c074_ttfc` record emitted per stage via `_apg_emit` (apg JSONL):

- `ttfc_active` = 1, `task` = t
- `ttfc_queries_delta`: eval queries scored by the two-view readout since the
  previous stage
- `ttfc_changed_delta`, `ttfc_changed_frac_delta`: argmin changes vs the
  single-view score on the same queries (computed from `d_pos` which is
  already part of `two_view_dist` — no extra pass)
- `ttfc_flip_dist_mean_delta`: mean `||normalize(f(flip(x))) − normalize(f(x))||`
  over the eval queries since the previous stage

Falsifier mapping: `ttfc_flip_dist_mean_delta ≈ 0` and `ttfc_changed_frac_delta == 0`
on all stages → inert; active yet six deltas not all > 0 or coverage
< 8/10 / < 16/20 → active but non-binding / falsified.
