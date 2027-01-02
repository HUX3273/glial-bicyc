# C142 TRI — research evidence

## 0. Startup Read Manifest (what this round actually read)

| # | path / ref | version | category | read | purpose |
| --- | --- | --- | --- | --- | --- |
| 1 | `_claim_C141.json` (claim result + `task`) | task `evolve_C141_01_6e41ccf1` g1 | constraint | full | task contract, postmortem C140, sibling C139, gates |
| 2 | `.../ms_cf98f4527a633cee/RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md` | snapshot 2027-01-02T00:39Z | constraint / navigation | full | hard constraints, module map |
| 3 | `.../ms_cf98f4527a633cee/RESEARCH_KNOWLEDGE.md`, `directions/A_A_MAP.md`, `directions/LONG_HORIZON_BRIEF.md` | snapshot | historical hypothesis | full | frontier, direction hint (non-binding) |
| 4 | `.../ms_cf98f4527a633cee/mechanism_fingerprints.json` | snapshot | historical hypothesis | filtered (C036/C043/C046/C054/C058/C059/C060/C071/C072/C074/C101/C123/C125/C126/C128/C130/C131–C140) | state/readout duplicate check |
| 5 | `src/approach/bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc.py`, `glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py` | 6198a4ef5 | source | full/partial | transport write sites (`_adapt_routed`, `_adapt_unrouted_quadrature`), `create_distributions`, `train_loop` covs_inverted, PGQ birth, flag table |
| 6 | `src/approach/h6_c074_ttfc.py`, `h6_c120_vpl.py`, `criterions/ce.py`, `src/main_incremental.py`, `fsccl74/run_h6_reset.py` | 6198a4ef5 | source | partial | two-view readout, `--normalize`, val split (10% of train), runner flags |
| 7 | `git diff 6198a4ef5 32e8ad6e7 -- src/approach tests` | `ar/C131-10ep` 32e8ad6e7 | source | full | development parent port |
| 8 | C140 evidence `candidates/C140/200ep/*` | `f6cac14b7` | raw evidence | result, diag, 4 matrices | failed reference |
| 9 | C131 evidence `candidates/C131/200ep/*` | `6762682c6` | raw evidence | result, diag, 4 matrices | strongest 200ep base |
| 10 | C137 / C138 200ep matrices, C139 10ep result | `485bd8d4c`, `61ea5efa9` | raw evidence | matrices/result | sibling forensics |
| 11 | `glial-bicyc/_c076_diag200_wt/.../C076/200ep_full_diag/telemetry/{P3,P0}/seed{0,1}/*` | `fa03a0f4c` | raw evidence | `diag_full_{pre,mid,post}_state.pt`, `val_features.pt`, `pgq_eval`, `lebt`, `apg_spectrum`, `stage_a`, `boundary_state` | covariance geometry + replay |
| 12 | `tools/autoresearch/{h6_rules.py,remote_runner.py}` | `_controller_wt` 24678f06b | constraint | partial | coverage definition, diag_counts aggregation (max over `h6_*` records), guard thresholds |
| 13 | `task.manual_research` | absent (`null`) | — | — | no binding manual research requirements this round |

Missing / stale: none relevant; snapshot fresh (`stale=false`, frontier
`49c1c121…`).  Not read: raw per-task JSONL for C131/C137/C138/C140 (not
archived); `ar/C076` source tree.

## 1. Source-level facts

* `create_distributions` (`bicyc.Appr.create_distributions:550-594`, overridden
  in `bicyc_lebt.Appr.create_distributions:936`) pools the two-view features
  of the training split and stores `means`, `covs = shrink_cov(cov_raw, shrink)`
  and `covs_raw`; the H6 override then initialises the PGQ birth cloud from
  `self.covs[c]` (`_pgq.on_birth(c, self.means[c], self.covs[c], t)`).
* Transport writes: `_adapt_routed` (LEBT path, t >= onset) and
  `_adapt_unrouted_quadrature` (pre-onset) write, for each old class,
  `mu_new = samples_new.mean(0)`, `cov_new = shrink_cov(cov_raw_new, shrink)`
  (plus the C004 shrink block, disabled on H6-AR) and `covs_raw[c] = cov_raw_new`
  (routed path only).
* Readout metric: `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))`
  (`bicyc.py:360-366`), used on L2-normalised `u` and `m_c` (`--normalize`).
* The radial direction of `Sigma_c` relative to `m_c` is therefore invisible to
  the readout's numerator (`u - m_c` is not radial) but enters `P_c` and the
  query-independent constant `m_c^T P_c m_c`.

## 2. Raw evidence

### 2.1 Failed reference / siblings

C140 200ep (ALGORITHM_GATE_FAILED, coverage): P0 `+1.206/+1.195/+1.020` cov
`[7,7]/10`, P3 `+0.582/+0.110/+3.510` cov `[10,12]/20`; VGR fired
(`vgr_stopped_early=1`, best epoch 89/89/66/19, `vgr_gap_max` 0.11/0.15/0.29/0.31)
and the post-refit AVP closure was accepted with 3.5-4.1x last-layer weight
inflation (`avp_w_norm_final` 23.8-28.0 vs 6.7-6.9; C131 AVP inert,
`avp_delta_w_norm=0`, `avp_fallback=1`).  C131 200ep (strongest base): P0
`+1.377/+1.890/+1.810` cov `[8,7]/10`, P3 `+0.796/+0.980/+6.045` cov
`[13,11]/20`.  C137 200ep: P0 `[8,6]/10`, P3 `[13,11]/20`.  C138 200ep: six
negative deltas, coverage `[2,2]`/`[5,4]` (retention collapse).  C139 10ep:
performance passed via Channel B (P0 cov 10/10, P3 15/20) but GUARD_FAILED
because no `ebpc_*` key reached `diag_counts.json`.

### 2.2 Covariance geometry (C076 200ep dumps, new forensics)

| dump | radial/tangential aged | radial/tangential newborn | cross term aged | s_c aged / newborn | replay acc parent → TRI |
| --- | --- | --- | --- | --- | --- |
| P3 s0 | 2.14 | 1.31 | nonzero | 0.860 / 1.000 | 0.488 → 0.572 |
| P3 s1 | 2.35 | 1.42 | nonzero | 0.836 / 0.996 | 0.500 → 0.556 |
| P0 s0 | 6.61 | 5.16 | nonzero | 0.613 / 0.677 | 0.562 → 0.576 |
| P0 s1 | 4.96 | 4.32 | nonzero | 0.674 / 0.718 | 0.646 → 0.668 |

After TRI: radial/tangential = 1.000 for both cohorts, `s_c` 1.001/1.000
(P3 s0), 1.005/1.006 (P3 s1), 1.004/1.006 (P0 s0), 1.001/0.997 (P0 s1).
Transport displacement at task 19: mean `||mu_mid - mu_pre|| = 14.08` (P3 s0,
79.5% of the prototype norm) and 20.87 (P0 s0, 159%); old–old mean pairwise
cosine 0.605 → 0.593 (P3), 0.622 → 0.432 (P0); newborn→nearest-old cosine
0.624 → 0.778 (P3), −0.175 → 0.851 (P0) (the pre-state lives in the previous
frame, so only the post-transport value is in the newborn's frame).

### 2.3 Related measurements used to reject other premises

* `trace(P_c) = 66.4-67.2` for every class (C046 premise absent).
* `log det C_c` spread −0.9..−3.8 vs margins ±0.3; adding `lam log det C_c`
  leaves the argmin unchanged (C071 premise null offline).
* train/val prototype direction gap `cos = 0.966-0.985` vs val split-half
  noise floor `0.883-0.952` (C132/C139 premise at/below noise floor).
* APG operator suppresses the CE feature gradient by 11-19% only
  (`grad_cls_norm_after/before` 0.81-0.89); KD/CE feature-gradient ratio 0.95
  (t1) → 3.26 (t19); feature norm 12.56 → 32.64.

## 3. Novelty (7-field fingerprint vs nearest prior state mechanisms)

| prior | failure source | intervened mechanism | key math | differs from C142 |
| --- | --- | --- | --- | --- |
| C054 (TPRC, 10ep P3 15/20) | raw vs normalised covariance | eval metric rebuild | `Pi Sigma Pi` (radial variance → 0 before shrink) | radial target is the shrink level, not the tangential mean; no cross-term handling; not at transport writes |
| C135 (LCT, 200ep fail) | QMC push-forward curvature | transported covariance write | `Sigma_lin = Cov(Y,X) Sigma^-1 Cov(X,Y)` blend | linearised regression moment, not radial/tangential projection |
| C130 (SCTW, 200ep fail) | cohort scale gauge | covariance write | scalar `g Sigma` | scalar trace gauge, no shape change |
| C137 (CNCT, 200ep fail) | newborn precision handicap | newborn covariance birth | correlation tempering to aged cond | newborn-only, condition-number target |
| C126 (NPCT, 10ep fail) | newborn precision | newborn covariance birth | spectral tempering `gamma = 1/(1+ln cond)` | newborn-only, spectral tempering |
| C125 (ADG, 10ep fail) | prototype hub drift | prototype means | scalar dispersion gauge | means, not covariance |
| C128/C138/C140 | anchor dose/split/refit | training / refit | — | training-side |

C142's fingerprint: failure_source = "stored covariance carries a readout-null
radial mode (variance along the class mean direction 2.14x/6.61x the
tangential mean for the aged cohort vs 1.31x/5.16x newborn) that biases the
normalised readout metric against the newborn cohort"; intervened_mechanism =
"`covs` / `covs_raw` at class birth and at every transport write";
key_math_change = "`Sigma -> Q Sigma Q + tau m m^T`, `tau = tr(Q Sigma Q)/(S-1)`".

## 4. Offline validation scripts

`_c142_tri_probe.py`, `_c141_radial_probe.py`, `_c141_transport_probe.py`
(workspace root, outside all worktrees) run against the C076 200ep telemetry
worktree.  Diagnostics only, not part of the payload.
