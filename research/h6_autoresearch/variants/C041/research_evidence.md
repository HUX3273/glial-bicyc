# C041 Research Evidence Index

## Source locations read (worktree base 8d02c33f52c9a61e3924dad9af0e6237fdbb2c82)

1. `fsccl74/run_h6_reset.py:81-101` — `patch_eval_official()` replaces
   `lebt_mod.Appr.eval` with `official_eval`; when `lebt_active` is True it calls
   `super(lebt_mod.Appr, self).eval(t, val_loader)` (i.e. `OfficialAppr.eval`), NOT
   `_evaluate_raw_gate`. Verified reason why C035/C036 readout edits were bit-identical
   to C015 at both 10ep and 30ep.
2. `fsccl74/run_h6_reset.py:406-453` — official argv includes `--normalize`, `--alpha 1.0`,
   `--beta 1.0`, `--lambda-bi 2.95`, `--lambda-cycle 2.0`, `--pair-preserve`,
   `--lambda-pair 0.05`, `--apg-mode lebt_apg_transport_aware`, `--apg-beta 1.0`,
   `--apg-diag-path diag/apg_s<seed>.jsonl`.
3. `src/approach/bicyc.py:350-365, 696-711` — after `adapt_distributions` and
   `create_distributions`, `covs_inverted` is computed from `shrink_cov(cov, 3)` then
   `norm_cov` (correlation matrix). Official `eval` uses L2-normalized features and means
   when `is_normalization=True`.
4. `src/approach/bicyc_apg.py:815-930` — `train_backbone` builds fresh task-local
   `criterion = self.criterion(local_C, self.S, ...)`, calls
   `self._route_features(features, t, P_np)` and `self.distill_bidirectional(t=t, base_loss=cls_loss, features=features_kd, ...)`.
5. `src/approach/bicyc_lebt_apg.py:12-26, 566-594` — transport-aware fusion applies `P`
   to CE/anti-collapse gradient only (`features_cls`), while `features_kd = features`
   (unrouted) and `P` mixes `0.25*((1-blend)*I + blend*P_APG)` with `0.75*P_old`
   (`apg_old_mix` default 0.75, `apg_blend` 0.10 from `ar_policy_overrides.json`).
6. `src/approach/lebt_controller.py:433-446` — `LEBTSpectralTransport.forward(x)` is
   `x + (self.net(x) - x) @ self.P`. `src/approach/bicyc.py:261-266` `_build_mlp` is
   `Linear-GELU-Linear` (no BatchNorm/Dropout), safe for side-effect-free `no_grad` pushforward.

## Historical Evidence / Candidate facts (immutable bundles on `autoresearch-evidence`)

- **C040 10ep** (`sha aec7be4a4e4f`, evidence commit `3dea9c09ec4e`, bundle
  `research/h6_autoresearch/candidates/C040/10ep/`):
  - P0 deltas `+1.29 / +0.4509 / +1.64`, coverage `7/10` (`terminal_deltas` =
    `[3.3, 0.0, 3.2, 1.2, 2.8, -1.0, 5.4, -0.2, 0.2, -2.0]`).
  - P3 deltas `+1.64 / +0.8926 / +0.41`, coverage `15/20` (`terminal_deltas` =
    `[2.0, 1.8, 1.6, 2.4, 5.4, -1.0, 6.6, 1.8, -1.2, 2.6, 0.6, 0.0, 9.0, -2.4, -3.0, 1.8, 2.8, 1.0, 3.8, -2.8]`).
  - C040 multiplied `blend` (0.10) by `g = 1 - (r_eff/S)^3`, whose effective weight on
    `P_APG` inside final `P` is `0.25*blend = 0.025*g` — a tiny operator change leaving
    newest-task deltas at `-2.0` / `-2.8` and narrowing P3 `d_F_last` from `+0.74` to `+0.41`.
- **C015 10ep** (`sha 7dfec324`, evidence `9eb9dcb0`): P0 `8/10` (`+1.44/+0.469/+1.73`),
  P3 `16/20` (`+1.94/+0.909/+0.74`); failing/weak tasks include P0 t1 `0.0`, t5 `-0.3`,
  t9 `-2.0` and P3 t8 `-0.8`, t13 `-2.0`, t14 `-2.4`, t19 `-2.6`.
- **C015 30ep** (evidence `e046e0ba`): P0 `5/10` (`d_F_last = -0.43`, `d_A_last = +0.02`),
  P3 `13/20`. Peak/forgetting decomposition on P0 30ep failing tasks t1,t3,t5,t6 is
  dominated by excess forgetting (e.g. t1 forgetting `17.5` vs B0 `13.9`).
- **C035 10ep/30ep** (`2642d260` / `f1c52725`) and **C036 10ep/30ep** (`e140d6b9` / `2952f13c`)
  produced accuracy matrices **bit-identical** to C015 at both budgets, confirming their
  readout-path changes were inert under `patch_eval_official`.
- **C034 10ep** (`6662ec3b`, evidence `fce0e70f`): per-sample projection of APG plastic
  gradient onto non-conflicting half-space failed with P0 `7/10` and P3 `13/20`; C034
  archive explicitly forbids relabelling another per-sample gradient projector.
- **C026 10ep** (`e17aab53`): replacing QMC cloud mean by `A(mu)` Jensen closure failed
  (P0 `6/10`, P3 `9/20`), indicating empirical pushforward cloud mean carries useful signal.
- **`remote_runner.py:162-172`** (read in `_controller_wt/tools/autoresearch`): harness
  `diag_counts` only counts lines in `pgq`, `pgq_eval`, `lebt`, `apg` JSONL files. Therefore
  `H6_MECHANISM_EVIDENCE.activation_counts` uses `["apg", "pgq"]` and `effect_counters` is
  `{}` so `h6_rules.evaluate_mechanism_evidence` checks real, present counters while our
  candidate-specific telemetry is written into `apg_s<seed>.jsonl` via `_apg_emit`.
