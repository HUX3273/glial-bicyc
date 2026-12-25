# C042 Research Evidence Index

## Verified source locations (worktree base 8d02c33f52c9a61e3924dad9af0e6237fdbb2c82)

1. `src/approach/bicyc_lebt.py:639-668` — `adapt_distributions` dispatches when `_pgq` is
   active: `_adapt_unrouted_quadrature` when LEBT inactive (`not lebt_active` or strategy
   `"none"`), else `_adapt_routed`. H6-AR always has `_pgq` (`quadrature_state_mode` =
   `"qmc_gaussian_closure"` in `src/approach/glia61/config.py`).
2. `src/approach/bicyc_lebt.py:795-800` (`_adapt_unrouted_quadrature`) and
   `bicyc_lebt.py:1380-1383` (`_adapt_routed`) — both execute:
   `if self.alpha > 0: ac, _ = loss_ac(z_old_to_new, self.beta); loss = loss + self.alpha * ac`.
   Runner `fsccl74/run_h6_reset.py:427-428` passes `--alpha 1.0 --beta 1.0`.
3. `src/approach/bicyc.py:31-37` — `loss_ac(features, beta)` computes `torch.cov(features.T)`
   Cholesky diagonal and returns `-torch.clamp(ch_diag, max=beta).mean()`. It is an
   anti-collapse variance-floor regularizer, not a pointwise transport term.
4. `src/approach/bicyc.py:362-365, 696-711` and `fsccl74/run_h6_reset.py:81-101` — canonical
   `acc_tag` uses `OfficialAppr.eval` via `patch_eval_official`, with `covs_inverted` =
   `inv(norm_cov(shrink_cov(cov, 3)))` and L2-normalized features/means. Because `norm_cov`
   converts covariance to a correlation matrix, multiplying a class covariance by a
   scalar leaves canonical readout precision unchanged — scalar trace gauges (C016) are
   readout-invisible, whereas correlation shape (`R_c`) is readout-visible.
5. `src/approach/bicyc_lebt.py:712-857, 1226-1550` — QMC pushforward
   (`_pgq.map_class(c, old_means[c], old_covs[c], ...)` → `samples_new.mean(0)` and
   `torch.cov(samples_new.t())` → `shrink_cov`) is left completely unchanged by C042.
   `get_adapter_optimizer` (`bicyc.py:676-680`) uses `MultiStepLR` milestones `(30,60,90)`
   stepped once per outer epoch; at 10ep (5 outer epochs) and 30ep (15 outer epochs) LR is
   constant `0.01`, while outer epoch count per boundary is the same (`nepochs // 2`)
   across P0 and P3 even though inner batches per epoch differ ~2x (R358 measured ~255 vs
   ~120 inner steps per map at 30ep).

## Historical evidence and immutable references

- **C015 30ep** (Evidence commit `e046e0ba`, C015 sha `7dfec324`): failed 30ep with P0
  coverage `5/10`, `d_A_last=+0.02`, `d_F_last=-0.43`, and P3 coverage `13/20`
  (`d_A_last=+1.35`, `d_A_inc=+0.346`, `d_F_last=+0.28`). Per-task decomposition of C015 30ep
  P0 matrix shows failing tasks t1,t3,t5,t6 suffer excess forgetting (`17.5` vs B0 `13.9`
  on t1; `10.1` vs `8.7` on t3; `8.5` vs `6.9` on t5; `7.2` vs `5.5` on t6), and on P3 early
  tasks t1–t5 lose terminally (`-3.4, -4.0, -0.2, -2.0, -1.6`) while late tasks gain.
- **C015 30ep covariance/SNR trajectory** (archived in C018 postmortem in
  `memory_snapshots/ms_50d6c3a762452610/knowledge_archive/C018.md`, citing C015 30ep logs):
  `lebt_old_sig_trace` grew `273.6→605.2` (P0) and `325.8→1984.6` (P3), while
  `lebt_old_between_trace` moved `143.7→160.3` (P0) and `156.7→388.7` (P3); old SNR dropped
  `0.525→0.265` and `0.481→0.196`. C018 archive explicitly noted "covariance shape is the
  readout-visible degree of freedom".
- **C040 10ep** (`3dea9c09`): P0 `7/10` (`d_F_last +1.64`), P3 `15/20` (`d_F_last +0.41`),
  newest tasks `-2.0` (P0 t9) and `-2.8` (P3 t19). C040's APG-blend rank decay had effective
  lever `0.25*blend` on `P` and never touched state pushforward or adapter fitting.
- **Closed/failed related mechanisms we avoid repeating**:
  - C016 scalar covariance gauge (readout-invisible under `norm_cov`);
  - C019 affine surrogate `W Σ W^T` pushforward replacement and C021 local-Jacobian
    covariance substitution (both failed 10ep; C042 keeps QMC nonlinear pushforward);
  - C018 APG `K` frame transport (active, overlap 0.94–0.97 near-identity, P0 `7/10`);
  - C035 / C036 readout-side edits (bit-identical to C015 at 10ep and 30ep because
    `patch_eval_official` bypasses `_evaluate_raw_gate`).
- **Harness diag counter constraint**: `remote_runner.py:162-172` only reports line counts
  of `pgq`, `pgq_eval`, `lebt`, `apg` files. C042 therefore writes candidate-specific
  records to `apg_s<seed>.jsonl` via `_apg_emit` and declares `activation_counts: ["apg", "pgq"]`
  with `effect_counters: {}` in `H6_MECHANISM_EVIDENCE`.
