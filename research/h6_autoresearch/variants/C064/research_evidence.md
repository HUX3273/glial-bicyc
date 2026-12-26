# C064 — evidence and source map (within-task KD anchor ramp)

## 1. Source positions (base `8a1d211f` = C015 `7dfec324` + harness sync)

| Object | Location | Fact |
|---|---|---|
| Routed KD term | `src/approach/bicyc_lebt.py:1206-1218` (`_distill_routed`) | `lam_bi = float(self.lambda_bi)`; task scales / BH / frac gain applied; `kd = lam_bi*(L_new2old+L_old2new) + lambda_cycle*(L_cycle_new+L_cycle_old) + lambda_pair*L_pair`; constant across epochs |
| Backbone loop | `src/approach/bicyc_apg.py:815` `train_backbone` | `self._apg_epoch = int(epoch)` set each epoch (line 882); LR schedule `MultiStepLR` milestones `(0.3, 0.6, 0.9) * nepochs` (`bicyc.py:664-671`); `total_loss.backward()` line 970; `clip_grad_norm_(flat_params, 1.0)` line 978 |
| Pre-LEBT path | `src/approach/bicyc_lebt.py:616-636` `_distill_bidirectional_raw` | when `not lebt_active` or `lebt_scope == "readout"` the official BiCyC distillation path is used (untouched by this candidate) |
| H6-AR config | `src/approach/glia61/config.py:354-361` | `H6-AR` entry; `FROZEN_H6_EFF` lines 20-48 hashes to `2d93f81d...b287` |
| Config dataclass | `src/approach/h6_invariant_ops.py:28-148` | last field `use_apg_support_refresh`; new fields appended at the end |
| Pre/post hooks | `src/approach/bicyc_lebt_apg.py:212` `pre_train_process`, `:419` `post_train_process` | `_apg_emit` writes JSONL to `diag/apg_s0.jsonl` |

## 2. Historical evidence cited

- C015 10ep seed0 (v3_strict passed): P0 +1.44/+0.469/+1.73, coverage 8/10; P3
  +1.94/+0.909/+0.74, coverage 16/20 (`verify/7dfec3241f23/result.json`).
- C015 30ep seed0 (failed): P0 +0.02/+0.268/-0.43, coverage 5/10; P3
  +1.35/+0.346/+0.28, coverage 13/20.
- C051 30ep seed0 P0 per-task diag deltas on LEBT-era tasks t5..t9: -0.4,
  -3.3, -0.4, -1.4, -1.2 (all negative; cited in the C053 design record).
- C015 10ep per-task terminal deltas: P0 `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8,
  0.2, 0.4, -2.0]`; P3 `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6,
  1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]` (verify result).
  The newest tasks t9 (P0) and t19 (P3) are purely acquisition (no forgetting
  component) and are negative in every candidate of the C016-C062 lineage.
- Legacy analyses `research/autoresearch/round115_peak_deficit_is_the_whole_gap.json`,
  `round116_lambda_bi_buys_peak_mechanism_spends_it.json`,
  `round123_transport_is_the_late_chain_cost.json`: the remaining per-task gap
  is the negative peak deficit on late tasks; the mechanism trades peak for
  retention; the goal requires redirecting the trade, not weakening it
  globally.
- C053 (RAH, radial-equalised CE head) and C054 (TPRC, tangent readout
  covariance) failed 10ep coverage (P0 8/10, P3 15/20 each), pointing to the
  training-time transport anchor as the remaining dominant channel.
- C030/C031/C040/C051/C057 changed *across-task* transport dose / anchor
  allocation / boundary LR schedule; C010/C024/C040/C052/C061/C062 changed the
  *spatial* protection subspace. No candidate changed the *within-task*
  temporal allocation of the LEBT KD anchor; the legacy `GLIA_APG_EPOCH_START/
  END` knobs exist only for APG routing and are never exposed by the runner.
- The do-not-repeat list forbids repeating the named spatial/dose designs as
  if untried; KDR is a new object (epoch-fraction schedule of the existing KD
  term, no geometry, no state, no new parameter).

## 3. Evidence boundaries

- Available postmortems report canonical deltas and per-task matrices, not
  per-epoch KD/CE gradient ratios. The candidate therefore carries its own
  per-task `h6_c064_kd_ramp` telemetry (`calls`, `min`, `max`, `mean`, `last`)
  and relies on `diag_counts` (`lebt`, `apg`, `pgq`) only as module activation
  evidence.
- `m(e)` depends on `self._apg_epoch`, which is set by
  `bicyc_apg.Appr.train_backbone` at every epoch for all variants using the
  APG training loop (H6-AR's MRO resolves `train_backbone` to that method).
- Pre-LEBT tasks (t < 5) and t = 0 are untouched; the hypothesis is restricted
  to the routed KD term.

## 4. Falsifier linkage

The card's `H6_MECHANISM_EVIDENCE` block declares `activation_counts`
(`lebt`, `apg`, `pgq`) that must stay non-zero in `diag_counts`; the
candidate-specific evidence is the `h6_c064_kd_ramp` records in
`diag/apg_s0.jsonl`. A run with `calls == 0` on routed tasks is an invalid test,
not a falsification.
