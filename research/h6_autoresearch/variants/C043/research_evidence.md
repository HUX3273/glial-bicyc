# C043 — Research Evidence and Provenance

## Source Locations (base commit `3ebf9d1e48d84b5bdb6fd056388e040c52b86e0c`)

- `src/approach/bicyc.py:595-660` — official adapter fit and moment transport loop;
  `bicyc_lebt.py` replaces the QMC-GC paths in `_adapt_unrouted_quadrature` and
  `_adapt_routed`.
- `src/approach/bicyc_lebt.py:712-856` (`_adapt_unrouted_quadrature`) and
  `src/approach/bicyc_lebt.py:1226-1629` (`_adapt_routed`): QMC cloud transport, moment
  writes, `self.covs`/`self.covs_raw` updates.
- `src/approach/bicyc_lebt.py:840-841` (unrouted) and `1586-1597` (routed): moment write
  points after which C043 pools `self.covs[:n_old]`.
- `src/approach/bicyc.py:359-365, 718-733` (`train_loop`, `shrink_cov`, `norm_cov`):
  canonical readout builds `covs_inverted` from `sym(shrink_cov(self.covs[i], 3))`, then
  `norm_cov`, then inverse. This is the exact readout channel C043 changes.
- `src/approach/h6_invariant_ops.py:155-252` — existing `apg_support_confidence`,
  `apg_pold_protection_weights`, `amap_separability_loss`; C043 adds its config fields and
  `pool_correlation_shapes` next to them.
- `src/approach/glia61/config.py:349-363` — registered `H6-AR` config; C043 enables its
  flag only there.
- `src/approach/bicyc_lebt_apg.py:621-625` — `_apg_emit` JSONL channel used for C043
  boundary telemetry (remote_runner counts `apg_s<seed>.jsonl` lines).

## Historical Candidate and Gate Evidence

| Candidate | Parent | Code SHA | 10ep P0 deltas (A_last/A_inc/F_last) | P0 cov | 10ep P3 deltas | P3 cov | Verdict |
|---|---|---|---|---|---|---|---|
| C015 | C009 | `7dfec3241f23` | +1.440 / +0.469 / +1.730 | 8/10 | +1.940 / +0.909 / +0.740 | 16/20 | 10ep PASS; 30ep FAIL |
| C040 | C015 | `aec7be4a4e4f` | +1.290 / +0.451 / +1.640 | 7/10 | +1.640 / +0.893 / +0.410 | 15/20 | 10ep FAIL |
| C041 (XPAS) | C015 | `505a1652de79` | +1.210 / +0.569 / +1.270 | 7/10 | +1.730 / +0.924 / +0.420 | 15/20 | 10ep FAIL |
| C042 (pure adapter) | C015 | `63e18f45e3e7` | +1.070 / +0.260 / +2.010 | 7/10 | +1.790 / +0.879 / +0.600 | 15/20 | 10ep FAIL |

Sources: `autoresearch-evidence` branch `research/h6_autoresearch/candidates/C042/10ep/result.json`,
`.../C041/10ep/result.json`, `.../C015/10ep/result.json`; candidate history snapshot
`ms_18c7f8781c4580e7/CANDIDATE_HISTORY.md`; memory reports
`autoresearch-lifecycle/reports/C041.md`, `C042.md`, and `knowledge_archive/C042.md`.

### Per-task terminal deltas of the parent C015 (10ep seed0)

- P0 (`acc_tag_matrix` terminal row minus B0 terminal row):
  `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`.
  Negative old-task deficits: t5 = -0.3 and latest t9 = -2.0; t1 tie.
- P3: `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8,
  -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
  Negative tasks: t8, t13, t14, t19. t8 peak is `+3.2` above B0 but forgetting is
  `17.4` vs B0 `13.4` (+4.0), i.e., a retention-side loss that C043 targets.
- C015 30ep evidence: P0 coverage 5/10, P3 13/20, `d_A_last=+0.02`, `d_F_last=-0.43`;
  raw within-class trace grew P0 273.6->605.2 (2.2x), P3 325.8->1984.6 (6.1x) while
  between-class scatter stayed nearly flat (SNR 0.525->0.265 and 0.481->0.196). This
  motivates stabilizing covariance geometry without changing its trace.

### Why C043 is not a repeat of prior covariance/readout attempts

- C016 `use_cov_gauge_closure`: scalar trace gauge fixed one scalar per class; C043
  preserves trace exactly and changes only off-diagonal correlation shape, pooling across
  classes.
- C019 `W Sigma W^T` / C021 Jacobian congruence / C032 raw sync / C038 residual / C039
  `C_slow` pushforward: all change the covariance transport or raw covariance generically
  and failed 10ep coverage (7/10 or worse); none uses cross-class equal-weight correlation
  pooling.
- C036 `covs_inverted_readout` self-distance gauge was computed after `train_loop` and
  never consumed by `patch_eval_official` canonical `acc_tag` (inert; identical matrices to
  C015). C043 writes `self.covs` *before* `create_distributions` and before `train_loop`
  recomputes `covs_inverted`, so its change is on the canonical path.
- C041/C042 changed feature/acquisition or adapter loss, not stored covariance memory;
  their coverage regressions demonstrate the need for a retention-side state mechanism
  that leaves means and newborn acquisition intact.

## Verification Evidence Recorded by This Worker

- New unit tests: `tests/test_h6_c043_cov_pooling.py` (9 tests): config gate, diagonal/trace/
  symmetry/PSD preservation, exact halfway pooled-correlation formula, scale invariance,
  input validation, boundary application + telemetry, fail-safe invalid path, integration
  in both adaptation paths, no forbidden tokens.
- Local CPU dry-run (torch 2.15) with only a `torchmetrics` import stub: 9/9 OK.
- Server CPU test evidence (independent fresh remote directory, SHA256-verified payload,
  `jittor_env`, `CUDA_VISIBLE_DEVICES=''`) is recorded in the candidate card and
  `_evidence_evolve_C043_01_bbe3977b/server_test_C043_*.json`.
- No training or GPU occupation was launched by Worker; formal experiments are
  Controller-scheduled.
