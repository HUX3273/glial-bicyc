# R331-A — Exact Backbone-Gradient Reprobe: report

**Status: complete. Offline, zero-update, no training, no candidate, no parameter change.** Taskbook: `brain/r331-offline-state-mining` @ `0894935ba1404b17388698b6005cb6642a6a5f4b` / `research/R331A_EXACT_BACKBONE_GRADIENT_REPROBE.md`. Input evidence: `executor/h6-autoresearch` @ `f2c8a2e240ba4e42bff852b0e9a74f3968005189`.

## 1. Correction applied

`scripts/r331a_exact_probe_one.py` is a NEW analysis-only script; all R330 scripts and JSON are untouched. For every eligible task boundary the exact legacy LEBT feature-gradient contract was reconstructed:

- `L_old2new = MSE(A_g(z_old), z_new.detach())` — target detached, so its direct backbone gradient is **exactly zero** (verified per task). R330 omitted this detach and therefore overstated `g_D`.
- Cycle terms use detached inner maps/targets — direct backbone gradient **exactly zero** (verified).
- Pair-preserve old-space term `lambda_pair * _pairwise_geom_loss(z_old.detach(), D_g(z_new))` is included with source `cos` metric and exact batch reduction; probe batch is 32 ≤ 128, so no random subsampling.
- New-space pair term has zero direct `z_new` gradient under source detach semantics.
- `lambda_bi_eff` is reconstructed from saved runtime flags: base `2.95 × task_scale(1.0) × bh_scale(1.0, GLIA_BH off) × frac_gain(1.0, kappa=0/off)`. **0 unresolved coefficients** in 204 probed tasks.
- AC is `alpha=1.0 × loss_ac(z,beta=1.0)`. Raw Cholesky fails for a 32×64 probe covariance in all 204 tasks, so the labelled 1e-3 jitter fallback was used; raw and jittered separation is reported below.
- Full `g_C`, `g_D_new2old`, `g_D_pair_old`, `g_D_batch`, `g_AC`, `g_total` tensors, scalar losses, coefficients, branch flags, tensor hashes and before/after parameter/buffer hashes are saved per task. `F_post` and `F_pull` are saved as full 64×64 matrices with eigensystems, quadratic forms and per-mode contributions. B0 uses the unwrapped D map; LEBT arms use routed `D_g`.

## 2. Validation (204 probed tasks: P0 5–9 × 3 arms × 3 seeds = 45; P3 5–19 × 3 arms × 3 seeds = 171 → 216 total, of which 12 pre-onset H6 tasks are inactive by design; 204 exact tasks)

- `L_old2new` backbone gradient exactly zero: **204/204**.
- Cycle direct gradient exactly zero: **204/204**.
- All loaded parameters and buffers byte-identical before/after: **204/204**.
- `g_total` vs sum of reconstructed components: **max relative error 8.83e-7** (threshold 1e-5).
- Effective coefficient unresolved: **0/204**.
- AC raw Cholesky unavailable: **204/204** tasks used the labelled 1e-3 jitter. Sensitivity check: comparing jitter 1e-3 vs 1e-2 gives 71% (P0/task9) and 101% (P3/task19) relative gradient change, but AC norm is small (≈0.0032/0.0036) versus CE norm ≈0.37/0.34 and D norm ≈0.22/0.52; pair-old gradient norm is 1e-5–3e-5. Neither term changes the qualitative CE/D geometry.
- `F_post`/`F_pull` are PSD within numerical tolerance; D_g Jacobians finite; original R330 SHA256 values unchanged.

## 3. Measured interactions (full per-task values in `r331_exact_gradients/` and aggregate JSON)

Absolute mean over all eligible tasks and seeds (negative = CE and D gradients oppose in that geometry):

| protocol | arm | Euclidean cos(g_C,g_D) | rho_F (F_post) | rho_F (F_pull) |
|---|---|---:|---:|---:|
| P0 | B0-H6WEIGHT | −0.0948 | −0.1484 | −0.1274 |
| P0 | C016 | −0.1134 | −0.0900 | −0.0417 |
| P0 | C017 | −0.1030 | −0.0792 | −0.0273 |
| P3 | B0-H6WEIGHT | −0.0353 | −0.0597 | −0.0630 |
| P3 | C016 | −0.0828 | −0.0504 | −0.0438 |
| P3 | C017 | −0.0812 | −0.0626 | −0.0485 |

C017 − C016 paired seed-mean deltas by task (descriptive onset uses |mean| above channel median and ≥2/3 seed sign agreement):

- P0 Euclidean cos: +0.008 (t5) → +0.019 (t8/t9); C017 is **less** conflicting than C016 late in T10. Old R330 cos delta was ~0 at t9, so the correction flips the P0 late signal.
- P0 rho_post: +0.001 → +0.026 (t9); rho_pull: +0.010 → +0.035 (t9). C017 is less readout-weighted conflict in P0.
- P3 Euclidean cos: small and alternating, −0.011 at t19. No consistent C017-specific increase in conflict.
- P3 rho_post: +0.009 (t5) → −0.055 (t19), onset t7, with negative excursions at t15/t17 (−0.073/−0.099); rho_pull: −0.034 at t19, onset t11. This is a P3-specific late readout-weighted conflict increase in C017, not visible in Euclidean cosine.
- Pair-old and AC contributions are too small to explain these directions; total gradient cancellation is dominated by CE vs routed new→old D.

## 4. Decision output

- **Euclidean conflict after correction:** still no reproducible C017-specific worsening across protocols; P0 actually shows less conflict than C016 at late tasks, P3 differences are small/mixed.
- **Fisher-metric interaction:** a readout-weighted CE/D opposition exists in all arms (negative rho_F), but C017 vs C016 separates by protocol: less negative in P0, more negative late in P3. This is a *protocol-dependent* interaction, not a uniform gradient-conflict mechanism.
- **Pair-preserve:** included and negligible at this probe scale; it does not drive the interaction.
- **Transport/readout-overlap:** unchanged from R330 (post-transport overlap partially supported in P3); R331-A does not add evidence for a transport-cause claim.
- **No candidate or formula is authorized by this result.** A D-router redistribution hypothesis would need to explain why P0 interaction improves while P3 interaction worsens; this taskbook does not authorize designing or testing one. All final acceptance conditions remain P0/P3 200ep A_last > B0, A_inc > B0, F_last < B0.

## 5. Artifacts

- `r331_exact_gradients/<protocol>_<arm>_s<seed>/metadata.json` — coefficients, branch flags, scalar losses, tensor hashes, before/after state hashes, per-task rho_F/quadratic forms/eigensystems.
- `taskXX_grads.npz` — full float32 `z_new`, `g_C`, `g_D_new2old`, `g_D_pair_old`, `g_D`, `g_D_batch`, `g_AC`, `g_total`.
- `taskXX_F_post.npy`, `taskXX_F_pull.npy` — full Fisher matrices in current feature coordinates.
- `scripts/r331a_exact_probe_one.py` — exact zero-update recomputation script.
- Aggregate JSON/CSV and text alongside this report.

No training, optimizer step, parameter update, source-algorithm change, new seed, candidate or 200ep run was performed.
