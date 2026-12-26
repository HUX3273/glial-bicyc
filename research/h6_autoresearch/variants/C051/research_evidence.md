# C051 SRWA — evidence and source map

## 1. Source locations (base commit 9d8505dcbf2c4518ace400b597f6bd79f1268f16)

| object | location | role |
| --- | --- | --- |
| default new→old anchor | `src/approach/bicyc_lebt.py` `Appr._distill_routed`, branch `elif _w is None:` (`L_new2old = F.mse_loss(z_old_hat, z_old)`) | the line C051 replaces conditionally |
| routed distiller | `src/approach/lebt_controller.py` `LEBTSpectralTransport.forward` (`x + (net(x)-x) @ P`) built by `LEBTController.wrap(net, "D")` with `P_D = U_old diag(M_D) U_old^T` from `LEBTController.build` | `D_g`; `M_D = floor_D + (1-floor_D)*core + bridge_D*bridge`, `floor_D=0.15`, `bridge_D=0.55` |
| old-frame prototype state | `Appr.means[:n_old]` at task `t` (written by the `t-1` boundary transport `_adapt_routed` / born in `create_distributions` at `t-1`) | `old_means` in `support_relevance_weights` (same frame as `old_model(x)` at task start) |
| H6-AR config | `src/approach/glia61/config.py` `candidate_h6_config("H6-AR")` (`use_amap_separability_apg=True`, `use_apg_support_refresh=True`) | candidate-only switch addition `use_support_relevance_anchor=True` |
| APG diagnostic channel | `bicyc_apg.Appr._apg_emit` → `apg_s<seed>.jsonl` (line-counted as `diag_counts["apg"]` by `tools/autoresearch/remote_runner.py::diag_counts`) | `c051_srwa_anchor` records |
| c015 support calibration | `bicyc_lebt_apg.Appr._install_apg_support_prior` / `_current_operator` (`P = 0.25*(0.9 I + 0.1 P_APG) + 0.75 P_old`) | unchanged by C051; context for the plastic-channel operator |

Frame fact used by the hypothesis: at the start of task `t`, `self.old_model =
copy.deepcopy(self.model)` is the `t-1` backbone; `self.means[:n_old]` were
written by the `t-1` boundary (`A_g` maps `t-2 -> t-1` feature frames) or born
at `t-1`; therefore `z_old = old_model(images)` and `means[:n_old]` share one
frame throughout `train_backbone(t)`.  This is the same frame argument used by
C015's `_h6_affine_support_teacher` (it fits the ridge-affine teacher on
`old_model(x) -> model(x)` pairs to anchor `adapter(old_means)`).

## 2. Quantitative motivation (canonical evidence, read-only)

C015 evidence bundle `autoresearch-evidence:research/h6_autoresearch/candidates/C015/`:

| item | P0 | P3 |
| --- | --- | --- |
| 10ep seed0 vector (A_last, A_inc, F_last deltas) | +1.440 / +0.469 / +1.730 | +1.940 / +0.909 / +0.740 |
| 10ep terminal coverage | 8/10 | 16/20 |
| 10ep terminal delta of newest task | t9 −2.0 | t19 −2.6 |
| 10ep birth delta of newest task | t9 −2.0 | t19 −2.6 |
| 30ep seed0 vector | +0.020 / +0.268 / −0.430 | +1.350 / +0.346 / +0.280 |
| 30ep terminal coverage | 5/10 | 13/20 |
| 30ep P0 failing tasks | t1 −0.8, t3 −1.7, t5 −1.2, t6 −2.2, t9 −0.5 | P3 births: t4 −3.4, t10 −6.4, t12 −2.4 |

Other candidates' outcomes cited in the frontier snapshot `ms_18cf5923f401e343`:
- C049 (FMRP, sha 011f30d245cc) failed 10ep: P3 d_F_last −0.06, coverage
  7/10 and 13/20; C050 (PSST, sha 0a743e5134d4) failed with 5/10 and 10/20.
- C047 (AFQC) failed P3 d_F_last −3.83 and coverage 12/20 despite large
  late-task acquisition gains: relaxing the anchor trades retention for
  acquisition.
- C040 found the late-chain plasticity cost comes from the LEBT transport
  channel rather than the distillation weight, and that the deployed APG
  dynamic channel has only 0.025 weight in the composite operator.

## 3. Novelty / anti-duplication check (mechanism fingerprints)

Scanned `mechanism_fingerprints.json` (C001–C052) on the seven fields:

- C008/C009 gate the *APG old-class suppression* globally by A-map drift /
  separability loss (one scalar per boundary).
- C013/C014/C015 are *state-prior* weights on the APG refresh/`P_old` (per
  direction, one vector per task).
- C030 normalises the A-map regression *per boundary* (one scalar per call).
- C040 decays the APG blend *per task*.
- C041 adds a cross-prototype separation loss on new features (global loss
  term, not a re-allocation of the existing anchor).
- C047 rewrites the anchor *target* globally (affine frame quotient).

None scores or reweights the *per-sample* anchor residual inside
`L_new2old`, and none uses the old-frame cosine alignment of `z_old` with the
stored old-class prototypes as the allocation variable.  C051 is therefore
new at the mechanism level (sample-level dose allocation of an existing loss
term), and it is independent of C052 (which rotates the protection subspace
of the plastic-channel projector).

## 4. What would support / refute the hypothesis

Support: with telemetry `weight_std_mean > 0` and `anchored_batches > 0` on
every routed task (P0 t≥6, P3 t≥6), 10ep seed0 clears all six signed deltas
and both coverage thresholds, and the newest-task terminal deltas (P0 t9,
P3 t19) improve over C015's −2.0 / −2.6.
Refute: non-degenerate weighted anchor yet no coverage/delta improvement, or
worse P3 retention (F_last) — then the sample-conditional anchor story is
false and the acquisition cost of `L_new2old` is not concentrated on samples
whose old-frame feature is near old-class prototypes.
