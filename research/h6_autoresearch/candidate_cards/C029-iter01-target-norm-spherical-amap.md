<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"The normalized Bayes readout discards positive radial rescaling, but the parent trains A_g with raw-coordinate MSE both during backbone learning and boundary adaptation. C029 replaces only this direct old-to-new A regression by MSE(y*||z||/||y||,z), preserving target-scale loss units while removing readout-irrelevant radial gradients. This should reduce accumulated angular transport error without changing D, cycles, QMC-GC closure, APG or LEBT routing.","activation_counts":["lebt","apg","pgq"],"effect_counters":{"c029_spherical_amap.backbone.calls":1,"c029_spherical_amap.adapt.calls":1,"c029_spherical_amap.backbone.non_unit_scale":1,"c029_spherical_amap.adapt.non_unit_scale":1,"c029_spherical_amap.adapt.chord_mse_mean":1},"falsifier":"The implementation test is invalid if any enabled t>0 task lacks backbone/adapt records with positive calls and finite losses, or if non_unit_scale remains zero on every call (the new loss was a numerical no-op). The claimed algorithmic benefit is falsified by any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or a later strict 30ep/200ep failure. Active loss replacement with early-task terminal losses or newest-task acquisition losses rejects this readout-alignment hypothesis rather than licensing a radial-weight sweep."} -->

# C029 — Target-norm spherical A-map regression

- **Candidate / parent:** C029 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; isolated worktree HEAD `e17d1f58c82368d35c3fcebe1f1e1817717bcc2a` has C015 as parent and only harness differences.
- **Chosen direction:** `F/open_direction: readout-consistent A-map regression`. The open-direction clue was followed, but the mechanism was selected independently from source and C028 evidence.
- **Single mechanism:** replace only direct old-to-new A-map coordinate MSE in backbone distillation and boundary adaptation. No D loss, cycle arithmetic, Gaussian state, covariance, routing basis/mask, APG operator/state, optimizer state, evaluator or B0 changes.

## C028 postmortem and failure model

C028 failed the official 10ep seed0 screen: P0 signed deltas were `+1.850/+0.609262/-0.170` with coverage 8/10; P3 were `-1.940/-1.754930/-11.560` with coverage 8/20. This rejects the specific frozen-D inverse-projection implementation as a strict improvement, not every conceivable inverse-consistency idea.

The immutable matrices show an age-structured failure. P0 terminal deltas were `[-3.3,-2.8,0,+0.3,+0.4,+2.3,+6.5,+2.7,+6.8,+5.6]`. P3 deltas were `[-17.8,-7.2,-3.8,-2.4,-1.6,-6.8,-3.0,+0.6,-6.8,-15.0,-13.8,-0.2,+6.4,+1.8,-8.0,+2.0,+0.6,+6.2,+16.6,+13.4]`. Relative to C015, early P3 tasks fell sharply while tasks 18/19 improved by `+11.6/+16.0` points. The working failure model is therefore recursive old-support/readout damage coexisting with enhanced late-task acquisition, not a global plasticity deficit.

C028's bundled `diag_counts.json` again contains only generic apg/lebt/pgq counts; its per-class acceptance and residual records were not retained in the immutable bundle. Consequently residual decrease and correction magnitude cannot be asserted. The matrix pattern is consistent with harmful repeated D-guided correction, but that causal interpretation remains a hypothesis. C029 does not adjust its step size or reuse D as an old-support teacher.

## Scientific hypothesis and mathematical derivation

In the normalized readout, a test feature and class mean enter as `n(x)=x/||x||`. Any `a>0` therefore satisfies `n(a y)=n(y)`: radial output scale is not a classification degree of freedom. The parent nevertheless optimizes

`L_parent = MSE(A_g(z_old), z_new.detach())`

in both A-map learning locations. A raw residual can spend gradient and clipped-update budget on the radial component that the readout later discards, while the same A-map recursively transports old-class means.

For prediction `y=A_g(z_old)` and detached target `z=z_new`, C029 uses

`r = ||z|| / max(||y||, eps)`,    `s(y,z)=r y`,

`L_C029 = MSE(s(y,z), z)`.

If `y=a z` with `a>0`, then `s(y,z)=z` and the loss is exactly zero. More generally the Jacobian has a radial null direction: `y^T (dL/dy)=0`, so the update supervises direction rather than output magnitude. Unlike plain unit-vector chord MSE, multiplying the normalized prediction by `||z||` retains target-scale units: multiplying both target and its corresponding radial scale by `c` multiplies the loss by `c^2`. No dose coefficient or running threshold is introduced.

The raw `y=z_new_hat` still feeds `r_old`, pair geometry and QMC transport. Only the scalar direct-A loss changes; D and `r_new=A_g(D(z_new).detach())-z_new` are untouched. The adaptation loss uses the same operator, so the final boundary A-map and the backbone warm start share one readout-consistent objective.

## Causal path and non-redundancy

1. **Stability:** A is the map that transports every old Gaussian mean. Direct angular supervision should reduce readout-visible old-centre error rather than correcting a state afterwards through an inverse teacher.
2. **Plasticity:** current-task targets remain available and detached exactly as before; removing only readout-irrelevant radial residuals should not buy retention by suppressing new-class learning.
3. **Protocol invariance:** `||y||` and `||z||` are per-sample current-pair statistics. No task index, class count, protocol label, epoch schedule or P0/P3 parameter enters.
4. **Long horizon:** per-task `chord_mse_mean` and `scale_abs_log_mean` measure the targeted residual and removed radial component. On promoted runs, the prediction is reduced early/task-age terminal loss rather than C028's newest-only gain, alongside all strict metric and coverage gates.
5. **Non-redundancy:** this is one A-regression operator. It does not inherit C027 cycle gradients, C028 cloud correction, C026 centre closure, covariance replacements, APG interventions or momentum transport.

## Predicted effects and falsification

1. Every enabled `t>0` task must emit both `backbone` and `adapt` records with positive `calls`, finite loss summaries and `c029_diag_complete=true`. Across eligible calls, `non_unit_scale>0` is required for a non-degenerate intervention; zero everywhere means the candidate was numerically identical to the parent.
2. The 10ep prediction is preservation or improvement of C015's strict pass: all six signed deltas positive, P0 coverage at least 8/10 and P3 at least 16/20. In particular, gains must not be confined to the newest tasks.
3. At 30ep/200ep, per-boundary chord residual and radial-scale telemetry must accompany a flatter task-age terminal-loss pattern than C015/C028. Any strict gate failure rejects the claimed benefit; unit tests cannot substitute.
4. If telemetry is active but A_inc or newest-task accuracy falls, the radial component was useful optimization conditioning or the angular objective under-constrains transport. If retention falls while late acquisition rises, readout-aligned A training still participates in a stability-plasticity trade and must not be retuned as a new candidate.

## Implementation grounding and verification

- `src/approach/h6_invariant_ops.py`: default-off `use_spherical_amap_regression`; target-norm spherical loss, detached-target gradient path, finite/shape guards and scalar diagnostics.
- `src/approach/bicyc_lebt.py`: direct-A loss replacement in `_distill_routed` and `_adapt_routed`; bounded per-task/per-phase counters. Raw cycle/QMC values and D loss remain unchanged; incompatible GLIA40/RMAR paths fail closed.
- `src/approach/lebt_controller.py`: actual `c029_spherical_amap` records enter the runner's per-task LEBT JSONL, with fail-closed completeness checks for enabled old-class tasks.
- `src/approach/glia61/config.py`: enable only registered `H6-AR`; C015, QMC controls and default config remain off.
- `tests/test_h6_c029_spherical_amap_regression.py`: radial nullspace, target-scale units, tangent gradient, detached target, malformed input, config scope, bounded telemetry and real-call-path checks.

An independent server copy was created from C015 `7dfec324...`, overlaid with five code/test payloads, and all five SHA256 hashes matched. With CUDA hidden, the training interpreter passed C029 9/9, C015 9/9 and R341 QMC 9/9 tests (27/27 total). No training or GPU job was launched. Controller alone will run the registered 10ep P0/P3 seed0 screen and any promoted stages.

## Research notes

Protocol SHA256 matched task `protocol-603da8a05f5a`; all 36 snapshot manifest files, four core hashes and `history_ref` matched snapshot `ms_96c5179ba4154470`. C028 raw evidence was read from immutable commit `d6221c7178002250af8afe126fd100c7c189ecd5`. The candidate changes no protected harness, evaluator, dataset, B0, Gate or Controller file.
