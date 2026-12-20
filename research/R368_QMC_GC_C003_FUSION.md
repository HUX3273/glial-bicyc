# R368 — QMC-GC × C003 Discriminative-Routing Fusion

**Status:** Brain mathematical design and source implementation complete; waiting for R367's active experiment batch to finish before Executor starts R368. No training has been run by Brain.  
**Branch:** `brain/r368-qmc-gc-c003-discriminative-routing`  
**Base:** `executor/h6-autoresearch` at `b2587831d63183e2b0b9ea3e6a747d5dcfca18d7`  
**Candidate:** `QMC-GC-C003`

## 1. Evidence selection — why this pair, and what is not being repeated

The candidate composes two already implemented mechanisms with cross-protocol 30ep positive evidence, but acts at different points in the H6 recurrence.

### C003: discriminative class-centre routing

Canonical paired 30ep means against matched B0-H6WEIGHT:
- P0: `Δ(A_last, A_inc, F_last) = (+0.343, +0.073, +0.113)`; (P_w) change +0.457 pp. Accuracy and (P_w) do not degrade, but F_last is slightly worse (+0.113).
- P3: `(+0.820, +0.275, −0.177)`; (P_w) change +0.643 pp. All three directions are favourable.

This was the only CYCLE-03 structural candidate recorded as SCREEN_PASS on both P0 and P3 at 30ep, but that historical screen is not equivalent to the current strict 3-metric + 70%-coverage acceptance rule.

**Important correction to the historical name:** C003 is not classifier-output EFM. In `lebt_controller.build()`, it uses the stored class-centre offsets `means - means.mean(0)` as a gradient proxy. Its scatter is exactly the centred class-mean scatter. The existing unit test explicitly verifies that, with one stored centre per pseudo-class, C002's `class_centered_sb` and C003's `efm_grad` produce the same weighted projector. Do not treat C002 and C003 as two independent methods or stack both.

### QMC-GC: deterministic Gaussian moment transport

Canonical paired 30ep means:
- P0: `(+0.233, +0.158, −0.137)`; aggregate three metrics favourable, but terminal coverage 6/10 fails the current 7/10 requirement.
- P3: `(+1.727, +0.823, −0.373)`; aggregate metrics favourable and coverage 16/20 passes the current 14/20 requirement.

QMC-GC replaces the random Monte-Carlo cloud used to transport each stored old-class Gaussian through the learned adapter with a run-seed-specific deterministic Sobol-normal design. It changes the sufficient-statistic state update, not the training loss.

### Why not combine C004, C006, C019, or JD/TAL again?

- C004 changes covariance shrinkage and angular structure losses on the same covariance/state-update path that QMC-GC replaces/feeds; it is not the cleanest orthogonal pair.
- C006's Bayes temperature/entropy code is wired in the APG evaluation probe rather than replacing the canonical shared BiCyc readout, so it is not a sound accuracy-side fusion premise.
- C019 is already being tested with QMC-GC by R367. R333 also shows C019's accuracy gains do not persist at 200ep. R368 should test a different positive 30ep mechanism, not duplicate R367's APG identity arm.
- R362–R366 JD/GBJD/TAL/cycle variants failed P3 10ep gates; no reason to revive them.
- C002 is mathematically equivalent to C003's class-centre scatter in the one-mean-per-class construction; no duplicate stacking.

## 2. Source-grounded mathematical coupling

Let the stored old-class Gaussian at boundary t be
\`\`\`
X_(c,t) ~ Normal(mu_(c,t), Sigma_(c,t))
A_t : R^S -> R^S
\`\`\`
where A_t is the task-local LEBT adapter trained by the existing H6 procedure.

The exact pushforward moments are
\`\`\`
mu*_(c,t+1)    = E[A_t(X_(c,t))]
Sigma*_(c,t+1) = Cov[A_t(X_(c,t))]
\`\`\`

QMC-GC approximates these moments using a deterministic whitened Sobol-normal design z_i:
\`\`\`
x_(c,i)             = mu_(c,t) + L_(c,t) z_i
mu_hat_(c,t+1)      = (1/N) sum_i A_t(x_(c,i))
Sigma_hat_(c,t+1)   = (1/(N-1)) sum_i (A_t(x_(c,i))-mu_hat_c)
                                      (A_t(x_(c,i))-mu_hat_c)^T
\`\`\`
The deployed code writes \`means[c]\`, \`covs[c]\`, and \`covs_raw[c]\` from these mapped samples. The same N=10000, S=64, run-seed derivation, covariance processing and adaptation strategy are retained; R368 does not tune them.

At the next task boundary, C003 constructs the class-centre matrix M whose c-th row is mu_c^T, the centring matrix H = I - 11^T/C_old, and the scatter
\`\`\`
G_t = (1/C_old) M^T H M
\`\`\`
The real C003 code's \`grad_z = centres - centres.mean(0)\` gives exactly this scatter up to the common 1/C_old scale. C002's one-centre-per-class between-class scatter gives the same matrix because its within-class term is zero. Since eigenvectors, participation ratio and relative spectral weights are invariant to a common positive scalar, the two paths yield the same weighted discriminative projector.

C003 then builds the old-space weighted projector
\`\`\`
P_old = U_old diag(w) U_old^T
M_A   = alpha I + (1-alpha) P_old
\`\`\`
and uses it in the existing LEBT directional operators. The M_D bridge is unchanged.

**The key non-additive coupling:** QMC-GC determines the transported class centres that become the next boundary's M; C003 turns those same centres into the next task's discriminative routing basis. Thus R368 is not merely “two switches turned on.” It tests whether lower-error Gaussian moment transport yields a more stable/useful class-centre scatter, which in turn yields a better LEBT old-space routing projector.

### First-order perturbation analysis

Let exact transported centres be mu*_c, QMC errors be e_c = mu_hat_c - mu*_c, and define centred matrices with rows
\`\`\`
d_c = mu*_c - mean_c(mu*_c)
r_c = e_c - mean_c(e_c)
\`\`\`
Then the scatter perturbation is exactly
\`\`\`
Delta_G = G_hat - G
        = (D^T R + R^T D + R^T R) / C_old
\`\`\`
Therefore
\`\`\`
||Delta_G||_2 <= (2 ||D||_2 ||R||_2 + ||R||_2^2) / C_old
\`\`\`
A common-mode shift in all class means cancels under centring; class-dependent transport errors are what rotate the discriminative basis.

If the top-k eigengap is gap_k = lambda_k(G) - lambda_(k+1)(G) > 0, Davis-Kahan gives
\`\`\`
||sin Theta(U_hat_k, U_k)||_2 <= ||Delta_G||_2 / gap_k
\`\`\`
C003's adaptive rank and soft spectral weights then convert this basis into a weighted projector. This is the mathematical bridge: improving class-dependent moment-estimation error can reduce routing-subspace error, particularly when the discriminative eigengap is not tiny.

**What is and is not proved:** Sobol/QMC can reduce integration error for sufficiently regular, effectively low-dimensional integrands; the GELU adapter is smoother than a hard-threshold map. But a finite deterministic design has bias and no universal improvement guarantee in 64 dimensions. The eigengap can also be small. So the derivation motivates the fusion and its falsifier; it does not prove that QMC-GC always improves the C003 basis. The run must measure actual end-to-end gains.

## 3. Cross-protocol hypothesis and falsifiers

P0's 30ep issue is that QMC-GC improves aggregate metrics but has only 6/10 terminal tasks positive. C003 contributes a discriminative old-class routing operator and had a positive P0 accuracy/average-accuracy screen, though its F_last direction was slightly worse. P3 is where QMC-GC already has its strongest aggregate and coverage evidence; C003's P3 directions are also all positive.

**Pre-registered R368 prediction:**
1. Relative to QMC-GC, adding C003 routing should increase P0 terminal positive-task coverage from 6/10 to at least 7/10, while preserving all three aggregate directions.
2. Relative to C003, adding QMC-GC should retain or improve P3 aggregate accuracy and keep P3 coverage at or above 14/20.
3. The fused method should pass the current gates independently on both protocols. No cross-protocol averaging and no claim of additive parent gains.

**Kill conditions:** either protocol fails any Stage-1 10ep gate; or either protocol fails any 30ep aggregate/coverage gate. Do not tune this candidate in place.

## 4. Exact implementation delta

Candidate `QMC-GC-C003` is **C003 plus QMC-GC**, not C019 plus QMC-GC.

Relative to C003, the only config field changed is
`quadrature_state_mode: "off" → "qmc_gaussian_closure"`.

Retained C003 settings:
- `spectral_basis_mode="efm_grad"` (class-centre offset proxy, not true classifier EFM);
- `use_adaptive_rank=True`, `min_rank=2`, `max_rank=12`;
- `use_soft_spectral_mask=True`;
- mature-onset settings `use_continuous_gate=False`, `use_drift_refresh=False`;
- APG remains on its original `lebt_apg_transport_aware` path (unlike C019);
- no new loss, no new controller, no change to adapter or readout.

Implementation changes on this branch:
1. Candidate registry entry and CLI variant ID.
2. QMC variant-to-mode validation map.
3. Runner run-seed and QMC diagnostic-path wiring.
4. Unit test that asserts the exact one-field delta from C003, router activation, and fail-closed QMC validation.

No changes to `h6_invariant_ops.py`, `bicyc_lebt.py`, QMC mathematics, official metrics, or baseline. `lebt_controller.py` receives only a candidate-specific fail-closed guard so this fused candidate cannot silently fall back to the covariance-only basis.

## 5. Executor handoff — queue after R367

R367 is already active per the user's instruction. **Do not interrupt it, change its branch/worktree, or launch R368 concurrently on the same GPU pool.** Once R367's active batch is complete and the working GPUs are released, Executor may validate this isolated branch.

### Stage 0 — code/runtime validation
1. Focused: `PYTHONPATH=src python -m unittest tests.test_h6_invariant_ops`.
2. Run the repository's established full test suite.
3. Verify `candidate_h6_config("QMC-GC-C003")` differs from C003 only in `quadrature_state_mode`.
4. Instantiate the approach and verify:
   - APG mode remains `lebt_apg_transport_aware` / base mode `plastic`, not `off`;
   - LEBT remains active;
   - `_h6_cfg.spectral_basis_mode == "efm_grad"`;
   - router is instantiated and produces a finite full (S	imes S) orthonormal basis from stored class centres;
   - `_pgq.mode == "qmc_gaussian_closure"`, `N=10000`, `S=64`, and `clouds == {}`;
   - runner sets `GLIA_H6_RUN_SEED`, `GLIA_PGQ_DIAG_PATH`, and `GLIA_PGQ_EVAL_DIAG_PATH`;
   - QMC `Z_sha256` matches QMC-GC for the same run seed and S.
5. Confirm no changes to `FROZEN_H6_EFF`, canonical evaluator, B0, or metric code; clean source tree; complete source/config/run manifests.
6. Confirm the C003 router is actually active after `lebt_controller.build()` and the QMC path is active at each old-class adapter transport. The candidate-specific fail-closed guard in this branch must raise on a C003 basis failure; covariance-only fallback is prohibited.

Stop and return to Brain if any check fails. No training before Stage 0 passes.

### Stage 1 — 10ep screen
After R367 has released the GPU pool, run exactly:
- P0, 10ep, seed 0;
- P3, 10ep, seed 0.

Use `QMC-GC-C003`, N=10000, S=64, full covariance, Bayes, normalized official readout, `lambda_bi=2.95`; same matched baseline identities as existing B0-H6WEIGHT cells. No baseline reruns, tuning, margin arms, JD/GBJD/TAL/cycle, C019 APG-off, covariance shrinkage, Bayes calibration, protocol-specific settings or extra loss.

Each protocol independently must satisfy:
- `A_last(candidate) > A_last(B0)`;
- `A_inc(candidate) > A_inc(B0)`;
- `F_last(candidate) < F_last(B0)`;
- strict terminal per-task coverage ≥70%: P0 ≥7/10; P3 ≥14/20.

If either protocol fails, stop and archive. No 30ep.

### Stage 2 — 30ep validation
Only after both Stage-1 protocols pass, run exactly P0/P3 × seeds 0/1/2 at 30ep. Pair with exact protocol/budget/seed matched B0-H6WEIGHT, reusing verified baselines.

Each protocol independently must satisfy mean paired:
- `ΔA_last > 0`;
- `ΔA_inc > 0`;
- `ΔF_last < 0`;
- strict terminal coverage ≥70% (P0 ≥7/10; P3 ≥14/20).

Report each seed's paired deltas, SD, per-task terminal deltas, coverage, canonical matrices and hashes, `P_w=A_last+F_last`, `acc_tag`/manifest identities, and QMC/router activation telemetry. No cross-protocol averaging.

If both protocols pass, return to Brain. **No 200ep is authorized by this taskbook.**
