# C141 PRN — research evidence

## 0. Startup Read Manifest (what this round actually read)

| # | path / ref | version | category | read | purpose |
| --- | --- | --- | --- | --- | --- |
| 1 | `_claim_C141.json` (claim result + `task`) | task `evolve_C141_01_6e41ccf1` g1 | constraint | full | task contract, postmortem C140, sibling C139, gates |
| 2 | `glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_cf98f4527a633cee/RESEARCH_CONSTITUTION.md` | snapshot 2027-01-02T00:39Z | constraint | full | hard constraints |
| 3 | `.../ms_cf98f4527a633cee/H6_CURRENT_ARCHITECTURE.md` | snapshot | source navigation | full | module map |
| 4 | `.../ms_cf98f4527a633cee/RESEARCH_KNOWLEDGE.md` | snapshot (frontier sha 49c1c121…) | historical hypothesis | full | frontier, do-not-repeat |
| 5 | `.../ms_cf98f4527a633cee/directions/A_A_MAP.md`, `LONG_HORIZON_BRIEF.md` | snapshot | historical hypothesis | full | direction hint (non-binding), long-horizon observables |
| 6 | `.../ms_cf98f4527a633cee/mechanism_fingerprints.json` | snapshot | historical hypothesis | filtered (C029/C030/C046/C053/C054/C055/C059/C060/C065/C071/C072/C074/C076/C094/C101/C102/C103/C110/C117/C119/C123/C124/C125/C126/C128/C129/C130/C131–C140) | mechanism-level duplicate check |
| 7 | `.../ms_cf98f4527a633cee/knowledge_archive/C022.md`, `C023.md`, `C132.md` | snapshot | historical hypothesis | partial (headers/increments) | check earlier readout/val-prototype attempts |
| 8 | `src/approach/bicyc_lebt.py` (base 6198a4ef5) | 6198a4ef5 | source | full | `_distill_routed`, `_adapt_routed`, `_adapt_unrouted_quadrature`, `create_distributions`, `eval` |
| 9 | `src/approach/bicyc_lebt_apg.py` (base) | 6198a4ef5 | source | full | `post_train_process`, `_current_operator`, `eval` |
| 10 | `src/approach/bicyc_apg.py` (base) | 6198a4ef5 | source | partial (signatures, `_apg_emit`) | telemetry channel |
| 11 | `src/approach/bicyc.py` (base) | 6198a4ef5 | source | partial (lines 303-782) | `eval`, `train_loop`, `create_distributions`, `distill_bidirectional` |
| 12 | `src/approach/glia61/config.py` (base) | 6198a4ef5 | source | full | H6-AR flag table |
| 13 | `src/approach/h6_invariant_ops.py` (base) | 6198a4ef5 | source | partial (config dataclass) | flag layout |
| 14 | `src/approach/h6_c074_ttfc.py`, `h6_c120_vpl.py` (base) | 6198a4ef5 | source | full | deployed two-view readout, VPL closure |
| 15 | `src/approach/criterions/ce.py`, `src/main_incremental.py`, `fsccl74/run_h6_reset.py` | 6198a4ef5 | source | partial | CE head, loader/val split, runner flags (`--normalize`, lr, wd) |
| 16 | `git diff 6198a4ef5 32e8ad6e7 -- src/approach tests` (C122+C131 stack) | `ar/C131-10ep` 32e8ad6e7 | source | full | development parent port |
| 17 | C140 evidence `research/h6_autoresearch/candidates/C140/200ep/{result.json,diag_counts.json,per_seed/*}` | evidence commit `f6cac14b7` | raw evidence | result + diag + all 4 acc_tag matrices | failed reference forensics |
| 18 | C131 evidence `candidates/C131/200ep/{result.json,diag_counts.json,per_seed/*}` | evidence commit `6762682c6` | raw evidence | result + diag + all 4 matrices | strongest 200ep base |
| 19 | C137 / C138 200ep matrices, C139 10ep result | `485bd8d4c`, `61ea5efa9` | raw evidence | matrices/result | sibling forensics |
| 20 | `glial-bicyc/_c076_diag200_wt/.../C076/200ep_full_diag/telemetry/{P3,P0}/seed{0,1}/*` | worktree `fa03a0f4c` (C076 200ep full-diagnostic rerun) | raw evidence | `diag_full_{pre,mid,post}_state.pt`, `val_features.pt`, `pgq_eval`, `lebt`, `apg_spectrum`, `stage_a`, `boundary_state` | readout replay + state geometry |
| 21 | `tools/autoresearch/{h6_rules.py,remote_runner.py,lifecycle.py}` | `_controller_wt` 24678f06b | constraint | partial | coverage definition, `diag_counts` aggregation (max over `h6_*` JSONL records), mechanism-evidence guard |
| 22 | `task.manual_research` | absent (`null`) | — | — | no binding manual research requirements this round |

Missing / stale / unread: the task `memory_freshness.stale == false`
(snapshot `ms_cf98f4527a633cee`, frontier sha `49c1c121…`, refreshed
2027-01-02T00:40Z) — no newer completed result exists at claim time.  Not
read: the C076 source snapshot under `ar/C076`; the `C121/C123` archives;
per-task raw JSONL for C131/C137/C138/C140 (not in the evidence bundles; only
aggregated `diag_counts` and matrices are archived).

## 1. Source-level facts

* Deployed readout: `bicyc.Appr.eval` (patched by `patch_eval_official`),
  `--normalize` on, C074 TTFC on:
  `u = normalize(f(x))`, `m_c = normalize(means[c])`,
  `d_c = (u - m_c)^T covs_inverted[c] (u - m_c)`, `pred = argmin_c d_c`
  (`src/approach/bicyc.py:700-737`, `h6_c074_ttfc.two_view_dist`).
* `covs_inverted` is rebuilt at the end of `train_loop`:
  `covs[i] = sym(shrink_cov(covs[i], 3))`, `norm_cov(covs)`, `inv`
  (`src/approach/bicyc.py:360-366`).
* `post_train_process` runs after `train_loop` and before the stage test
  loop (`incremental_learning.py:53-57`, `main_incremental.py` stage loop).
* Telemetry: `remote_runner.diag_counts` aggregates numeric fields of
  `event` starting with `h6_` in `diag/apg_s{seed}.jsonl` as the **max** over
  records (`tools/autoresearch/remote_runner.py:323-362`); the guard checks
  `activation_counts > 0` and `effect_counters >= min` on every per-seed cell
  (`h6_rules.evaluate_mechanism_evidence`).

## 2. Raw evidence (numbers used in the design)

### 2.1 Failed reference C140 (200ep) and strongest base C131 (200ep)

| candidate | P0 d_A_last / d_A_inc / d_F_last | P0 cov | P3 d_A_last / d_A_inc / d_F_last | P3 cov |
| --- | --- | --- | --- | --- |
| C131 (C120+C122+MGO) | +1.377 / +1.890 / +1.810 | [8,7]/10 | +0.796 / +0.980 / +6.045 | [13,11]/20 |
| C140 (C131+VGR) | +1.206 / +1.195 / +1.020 | [7,7]/10 | +0.582 / +0.110 / +3.510 | [10,12]/20 |
| C137 (C120+C122+MGO+CNCT) | +1.378 / +1.955 / +1.945 | [8,6]/10 | +0.744 / +0.805 / +6.055 | [13,11]/20 |
| C138 (BCA) | −8.40 / −1.64 / −14.18 | [2,2]/10 | −13.95 / −5.86 / −20.00 | [5,4]/20 |

C140 200ep per-task terminal deltas (P3 s0):
`[+15.6,+8.0,+10.8,+9.6,+6.6,+4.0,+3.2,-1.6,-3.6,-2.6,-6.8,-0.2,+1.0,-2.2,+2.0,+0.8,-4.8,-6.6,-7.2,-13.6]`;
P0 s0: `[+0.6,+2.1,+2.9,0.0,+1.7,+2.6,+2.0,-4.7,-1.9,-0.2]`.
C140 `vgr_stopped_early=1` on all four cells (`vgr_best_epoch` 89/89/66/19,
`vgr_gap_max` 0.11/0.15/0.29/0.31) and the post-refit AVP closure was accepted
with a 3.5-4.1x last-layer weight inflation (`avp_w_norm_final` 23.8-28.0 vs
`avp_w_norm_before` 6.7-6.9), while on C131 AVP was inert
(`avp_delta_w_norm = 0`, `avp_fallback = 1`).  C140 therefore did not isolate
"refit overfitting" from "AVP closure inflation".

### 2.2 Sibling C139 (10ep GUARD_FAILED)

C139 (BATR, val-split newborn prototype shrinkage) passed the 10ep
performance screen through Channel B (P0 `+2.70/+0.97/+1.68` cov 10/10; P3
`+2.41/+1.34/+0.86` cov 15/20) but its declared counters (`ebpc_*`) are
**absent from `diag_counts.json`** (no `ebpc_*` key on either cell), so the
mechanism-evidence guard saw `activation counter ebpc_active = 0`.  It is a
telemetry/guard failure, not a Gate performance falsification.

### 2.3 C076 200ep full-diagnostic state replay (new forensics)

`P3/seed0` task 19 (95 old + 5 newborn classes), deployed state:

* readout replay on the 250 newborn validation features: deployed 0.488,
  errors 128, of which 121 → old classes, 7 → other newborn; plain cosine
  0.516; identity-vs-deployed metric sweep 0.516 (lam 0) → 0.488 (lam 1).
* `s_c = m_c^T P_c m_c`: aged 0.860, newborn 1.000 (P3 s0); 0.836/0.996
  (P3 s1); 0.613/0.677 (P0 s0); 0.674/0.718 (P0 s1).
* wrong predictions: `s_pred - s_true = -0.138` (mean), `-0.147` (median).
* PRN replay accuracy: 0.740 (P3 s0), 0.696 (P3 s1), 0.672 (P0 s0),
  0.706 (P0 s1).
* radial/tangential variance ratio of stored covariances: aged 2.14 vs
  newborn 1.31 (P3 s0); 6.61 vs 5.16 (P0 s0).
* trace(P_c) = 66.4-67.2 for every class (no trace premise for C046).
* log det C_c spread -0.9..-3.8 (mean -1.53) vs distances ~0.1-1.2 and
  margins ±0.3 — adding `lam log det C_c` leaves the argmin unchanged
  (offline replay 0.488 for lam 0.1..2.0), consistent with C071's 10ep
  failure.
* train/val prototype direction gap: `cos(train_proto, val_mean) =
  0.966-0.985` while the val split-half noise floor is `0.883-0.952`
  (P3/P0, both seeds) — the C132/C139 memorisation-bias premise is at or
  below the sampling-noise floor at 200ep, and the val mean improves the
  query-prototype cosine by only +0.01..+0.02.
* backbone-training telemetry (C076 200ep P3 s0): feature norm 12.56 (t1) →
  32.64 (t19); KD/CE feature-gradient ratio 0.95 (t1) → 3.26 (t19);
  KD loss 1.34 → 4.56; CE loss ~0.33-0.47; APG operator suppresses the CE
  feature gradient by only 11-19% (ratio 0.81-0.89); K_trace 2.1e5 → 4.5e6.

## 3. Novelty (7-field fingerprint vs nearest prior mechanisms)

| prior | failure source | intervened mechanism | key math | differs from C141 |
| --- | --- | --- | --- | --- |
| C071 (10ep fail) | missing Gaussian normalising constant | eval score | `+ log det C_c` | different term; measured null effect offline |
| C046 (10ep fail) | heterogeneous `trace(P_c)` | eval metric | `P_c * tau*/tau_c` | traces already equal (66.4-67.2) |
| C036 (30ep fail) | self-distance miscalibration | eval metric | `g_c = tr(P_c Sigma_c)/D` | different statistic |
| C124 (10ep fail) | prototype hubness | eval score | centrality `kappa_c` | different statistic |
| C072 (10ep fail) | origin dependence | eval | centre prototypes | different |
| C054 (10ep 15/20) | raw vs normalised covariance | state write | `Pi Sigma Pi` | state-side, not scoring; no `s_c` normalisation |
| C128/C097 | anchor dose vs feature scale | training loss | `s = sqrt(E_ref/E_ema)` | training-side, failed 200ep |
| C131/C135/C136/C137/C138/C139/C140 | anchor gate / covariance write / APG / newborn cov / anchor split / newborn prototype / refit stop | state/training | various | none touches the readout constant `s_c` |

C141's fingerprint: failure_source = "newborn queries captured by aged
prototypes at 200ep because the normalised-Mahalanobis readout contains the
query-independent class constant s_c = m_c^T P_c m_c (aged 0.84-0.86, newborn
~1.00)"; intervened_mechanism = "`self.covs_inverted` (readout precision)";
key_math_change = "`P_c -> P_c / (m_c^T P_c m_c)`".

## 4. Offline validation script

`_c141_readout_probe.py`, `_c141_readout_probe2.py`, `_c141_readout_probe3.py`,
`_c141_residual_probe.py`, `_c141_valproto_probe.py`,
`_c141_radial_probe.py`, `_c141_transport_probe.py` (workspace root, outside
all worktrees; run against `glial-bicyc/_c076_diag200_wt/.../telemetry`).
These are research diagnostics, not part of the candidate payload.
