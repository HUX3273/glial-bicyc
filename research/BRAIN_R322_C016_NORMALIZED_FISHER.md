# Brain R322 — C016 correction for the normalized BiCyc readout

**Status: corrected implementation committed; repository tests and remote integration validation are pending. No performance evidence exists.**
**Branch:** `executor/h6-autoresearch`
**Candidate identity:** `h6_variant=C016` (same single-factor candidate; revised source identity).
**Supersedes:** the unnormalized-readout assumption and execution handoff in R320. R320 remains historical; do not execute its old handoff.

## 1. Ruling on R321

R321 is an implementation block, not a negative performance result. The Executor followed the fail-closed instruction correctly. The frozen runner always passes `--normalize`; the official evaluation therefore normalizes both query features and stored means, and uses the inverse of the correlation-normalized, regularized covariance. The R320 implementation incorrectly rejected this registered readout.

Do not change the runner, disable normalization, switch to another classifier, bypass the guard, or silently fall back to the covariance basis. The candidate must be derived from the exact registered readout.

## 2. Exact normalized readout and corrected Fisher

At evaluation, BiCyc computes

```text
u(z) = F.normalize(z, p=2, dim=-1)
v_k  = F.normalize(mu_k, p=2, dim=-1)
d_k^2(z) = (u(z) - v_k)^T Q_k (u(z) - v_k)
s_k(z) = -d_k^2(z)
```

where `Q_k = appr.covs_inverted[k]`. When normalization is active, this is the inverse of the covariance after the official `shrink_cov(cov, 3)` and `norm_cov` operations. In particular, `norm_cov` divides each covariance entry by the product of the corresponding marginal standard deviations. The C016 implementation must consume these exact current `covs_inverted` tensors, not reconstruct a different precision.

The router basis is consumed in the raw H6 feature coordinates. Therefore the normalized-space score gradient must be pulled back through the L2-normalization map. At a stored old-class probe `z=mu_i`, define

```text
u_i = mu_i / ||mu_i||_2
v_k = mu_k / ||mu_k||_2
J_i = (I - u_i u_i^T) / ||mu_i||_2
g_ik = J_i^T [-2 Q_k (u_i - v_k)]
p_ik = softmax_k( - (u_i-v_k)^T Q_k (u_i-v_k) )
gbar_i = sum_k p_ik g_ik
F_i = sum_k p_ik (g_ik-gbar_i)(g_ik-gbar_i)^T
F_old = (1/C_old) sum_i F_i
```

For the exact PyTorch `F.normalize` clamp, the implementation uses `J_i=I/eps` when `||mu_i|| <= eps`; otherwise it uses the tangent-space Jacobian above. This is the chain rule for the same score that the official evaluator uses, with the gradient expressed in the raw feature coordinates needed by LEBT.

When `appr.is_normalization` is false, the same helper uses `J=I` and the unnormalized formula. This branch is retained for correctness outside the registered runner; P0/P3 must use the normalized branch.

The implementation still uses the deterministic uniform prototype quadrature from R320. It is EFC-inspired predictive sensitivity, not the original EFC empirical Fisher: no old images or replay are introduced. Adaptive rank (PR, 2–12), the existing soft spectral mask, LEBT routing and losses are unchanged. No additional candidate knob is introduced.

## 3. Code changes

Commits on `executor/h6-autoresearch`:

- `f60ffc7e6bf98a7224978affa685c06b7b1c48d2` — exact normalized-readout Fisher pullback in `h6_invariant_ops.py`; helper supports normalized and unnormalized readouts.
- `86c90aad71c7c172a06b3deb76d2e274da9b6530` — remove the incorrect unnormalized-only guard; select geometry from `appr.is_normalization`; record the geometry.
- `26d0466736cf55fddd95c5b63cded9b5d7315bd4` — compare the normalized formula against an independent autograd reference and test its class-permutation and inverse-square scale laws.

The registered candidate remains isolated: `spectral_basis_mode=mahalanobis_predictive_fisher`, adaptive rank 2–12 and soft mask on; covariance shrinkage, angular SCC, bidirectional loss scaling, Bayes temperature calibration and entropy fusion remain off.

### Per-task evidence serialization

R321 correctly found that the build record was only in `LEBTController.records`, while the frozen runner writes `glial_diag(t)` to `diag/lebt_s*.jsonl`. R322 copies these fields into each per-task JSONL record:

- `old_basis_src`
- `old_basis_geometry` (`l2_normalized_mahalanobis` for the registered run)
- `old_basis_rank`
- `old_basis_entropy`

Tasks before the first eligible LEBT build may have null basis fields. Every eligible C016 build (starting at the registered H6 LEBT onset) must report the predictive-Fisher source, normalized Mahalanobis geometry, rank 2–12 and finite entropy. No fallback is allowed.

## 4. Validation already performed by Brain

An independent local PyTorch CPU check compared the vectorized normalized Fisher formula with direct autograd of the exact `F.normalize -> Mahalanobis score` path:

- maximum absolute matrix error: approximately `3.5e-18`;
- relative Frobenius error: approximately `1.9e-16`;
- inverse-square feature scaling residual: approximately `1.4e-17`;
- the synthetic Fisher was finite, symmetric and positive semidefinite.

This local check used PyTorch 2.10.0. It is not the repository test suite, not a check under the server's PyTorch 1.12.1 environment, not runner integration evidence and not a performance result. Executor must run the repository tests on the server.

## 5. Executor handoff

The R321 failed directory must remain untouched. Re-run with a new run identity derived from the corrected HEAD; do not overwrite or relabel the old `STARTED` run. Do not rerun exact matched B0-H6WEIGHT baselines.

**Stage 0 — corrected source checks**

1. Verify branch `executor/h6-autoresearch`, exact current HEAD, clean worktree and corrected source manifest.
2. Run:
   ```bash
   python3 -m py_compile src/approach/h6_invariant_ops.py src/approach/glia61/config.py src/approach/lebt_controller.py tests/test_h6_invariant_ops.py
   PYTHONPATH=src python3 -m unittest tests.test_h6_invariant_ops -v
   ```
3. Re-run the C016 config isolation assertion from R320. Do not add any other candidate knobs.

**Stage 1 — one corrected integration diagnostic**

4. Launch only P0 / 10ep / seed 0 using the existing runner and queue workflow, with exact candidate signature `h6_variant=C016` and the frozen normalized runner. Use a new tag/run directory; retain the R321 failed directory untouched.
5. Confirm that the first eligible LEBT build succeeds and that the emitted task JSONL line contains:
   `old_basis_src=mahalanobis_predictive_fisher`,
   `old_basis_geometry=l2_normalized_mahalanobis`,
   rank in [2,12], finite entropy, and no covariance fallback.
6. Confirm the full 10ep P0 seed-0 run completes with canonical metrics and raw matrix available. This is an integration diagnostic only, not a screening pass or performance conclusion.

**Stop and return the P0/10ep/seed-0 evidence to Brain.** Do not launch the remaining 10ep cells, any 30ep run, or 200ep until Brain reviews the corrected live-path evidence. If Stage 0 or the diagnostic fails, stop and preserve all artifacts.

The existing registered ladder and acceptance contract are unchanged. After the integration diagnostic is accepted, the existing R320 10ep → 30ep screen can resume on P0/P3 with seeds 0/1/2, paired against exact existing protocol/budget/seed B0-H6WEIGHT rows. Each protocol must independently beat the matched baseline on mean `A_last` and `A_inc`, and lower mean `F_last`, using the canonical evaluator and raw stage×task matrices. No 200ep authorization is included here.
