# C112 — TLGC: Tangent-Linear Gaussian Closure for Old-Class Moment Transport

Variant B (`variant_worktrees[1]`), candidate **C112**, task `evolve_C111_01_b2921524`
(generation 1), base `09f9b2352a684f4dbdde5efc00e7fa7b6478ed5d`
(= C074 TTFC `3e2b5361` + harness sync `320acf09`).

Lineage: C015 → C074 TTFC (`3e2b5361`) → **C112 TLGC** (this candidate, on the C074
parent; independent of C111's C101 PVQ + FNIR stack).

## 1. Scientific problem and core hypothesis

H6-AR stores every old-class prototype as a Gaussian `(mu_c, Sigma_c)` in the current
feature frame. At every task boundary `bicyc_lebt.Appr.adapt_distributions` pushes that
memory through the boundary adapter `A_g = ctl.wrap(adapter, "A")`, a residual MLP under
the spectral mask `P_A` (`y = x + (net(x) - x) @ P_A`). The parent QMC-GC closure
(R341) draws a deterministic quadrature cloud `X = mu_c + Z L_c^T`
(`L_c = chol(Sigma_c)`), maps `Y = A_g(X)` and writes the sample moments
`mu'_c = mean(Y)`, `Sigma'_c = cov(Y)` into `means[c]`, `covs[c]` and `covs_raw[c]`.
The parent is therefore a **Monte-Carlo moment-matched Gaussian closure** of the
pushforward of a stored Gaussian through a nonlinear map.

**Core hypothesis (C112 TLGC).** For a nonlinear boundary map the moment-matched
pushforward differs from the tangent flow by curvature terms. Around the class centre
`mu`,

```
A_g(x) = A_g(mu) + J (x - mu) + r(x),     J = dA_g/dz |_mu,  r(mu)=0, Dr(mu)=0
mean(Y) = A_g(mu) + E[r(X)]
cov(Y)  = J Sigma J^T + Cov(r(X)) + cross terms
```

`Cov(r(X))` is positive semi-definite and is created anew at every hop. Along the
15–19 LEBT transport hops of P3 (vs 5 of P0) this closure adds a non-negative
dispersion to the stored covariances and a Jensen drift `E[r(X)]` to the stored
centres; both enter the canonical readout (`P_c = inv(norm_cov(shrink_cov(Sigma_c,3)))`,
`m_c = normalize(mu_c)`), the LEBT old-space basis (`covs_raw`), the slow-Ca operator
and the APG support confidence. The closure bias therefore compounds with task age and
with the number of boundaries (protocol length).

C112 replaces the closure rule itself by the **tangent-linear (extended-Kalman)
Gaussian closure at the class centre**:

```
mu'_c    = A_g(mu_c)
Sigma'_c = sym(J_c Sigma_c J_c^T),     J_c = dA_g/dz |_{mu_c}.
```

This closure composes exactly for the first-order flow
(`J_{A2 o A1}(mu) = J_{A2}(A_1(mu)) J_{A1}(mu)`), so the covariance carried through a
chain of boundaries is the Jacobian congruence of the composed map with no per-hop
curvature dispersion and no Monte-Carlo moment noise. The QMC pushforward is still
computed for telemetry only, so the closure innovation is measured on every boundary
and class (`c112_mu_innov_*`, `c112_cov_rel_*`, `c112_trace_ratio_*`).

## 2. Why this is not a re-parameterisation, dose change or duplicate

- C112 does not change the adapter, the loss, any weight, the masks, the readout, the
  optimizer or the training objectives; it changes only the mathematical rule mapping
  the stored sufficient statistics `(mu, Sigma)` through one boundary. No new parameter,
  threshold, task index or protocol literal enters.
- Distinct from C111 (FNIR): C111 is a training-time CE feature-gradient reinvestment
  in the APG-attenuated subspace using stored margin Fisher vs batch CE Fisher; C112 is
  a stored-state transition rule at task boundaries using the Jacobian of `A_g`.
  Different failure source, mathematical object, action path, telemetry and falsifier.
- Distinct from closure-edit history (verified against `knowledge_archive/` and
  `mechanism_fingerprints.json`): C011 rank-one skew injection; C016 covariance-trace
  gauge; C026 rigid cloud translation (Jensen mean removal preserving cloud
  covariance); C028 frozen-D Gauss-Newton inverse projection; C032 pre-onset raw-moment
  restoration; C033 boundary-covariant `C_slow` transport (centre-Jacobian covariance
  mentioned only as an open question, not implemented); C042/C043 correlation pooling;
  C044 adapter Polyak averaging; C048 spherical Fréchet prototype write; C082/C085
  GBLS gauge-fix covariance averages. All keep the cloud moment-matched state and patch
  a scalar/rank-one/projection coordinate; C112's object is the differential flow
  itself `(A(mu), sym(J Sigma J^T))`, which has an exact composition law in the tangent
  category.
- Distinct from the failed reference C110 RGF (additive angular objective, catastrophic
  10ep) and sibling C109 SCC (CE/KD conflict projection): C112 touches neither the
  loss nor the CE/KD gradient; it leaves the training trajectory's objectives untouched.
- Distinct from boundary-refit family C030/C037/C057/C068/C073/C090/C105/C106: those
  change the adapter's training pairs, basis, schedule, initialisation or regulariser;
  C112 keeps the adapter training bit-identical and changes only how its action on the
  stored Gaussians is converted into stored moments.

## 3. Mathematical derivation

Let a stored old class be `N(mu, Sigma)`, `Sigma = Sigma^T >= 0`, and
`A : R^S -> R^S` (`S = 64`) the routed boundary map. Let `X = mu + L eps`,
`L L^T = Sigma`; the QMC cloud uses a fixed whitened Sobol design `Z` (exact sample
mean 0, sample covariance I). Taylor expansion at `mu`:

```
Y = A(X) = A(mu) + J L eps + r(X)
mu_cloud    = A(mu) + E_Z[r(X)]
Sigma_cloud = J Sigma J^T + E_Z[(r - E r)(r - E r)^T]
              + J L E[eps (r - E r)^T] + E[(r - E r) eps^T] L^T J^T
```

C112 writes

```
mu_TL    = A(mu)
Sigma_TL = sym(J Sigma J^T).
```

Properties:

1. **PSD.** `Sigma >= 0` and `J Sigma J^T >= 0`; `_sym` keeps symmetry exact.
2. **Composition.** `D(A_2 o A_1)(mu) = J_2(A_1(mu)) J_1(mu)`, so
   `Sigma_2 = J_2 (J_1 Sigma J_1^T) J_2^T = (J_2 J_1) Sigma (J_2 J_1)^T`.
   The tangent closure transports covariance by the exact tangent of the composed map;
   the cloud closure adds a fresh curvature term at each hop.
3. **Affine limit.** If `A` is affine, `r = 0` and the two closures coincide exactly in
   population; the whitened cloud reproduces the affine moments up to float32 rounding,
   so the closure innovation is ~0 by construction (verified in CPU contract test V3).
4. **Readout coupling.** The canonical readout (`bicyc.Appr.eval` under `--normalize`,
   C074 TTFC on) scores `s_c(x) = 0.5[q_c(u_+) + q_c(u_-)]`,
   `q_c(u) = (u - m_c)^T P_c (u - m_c)`, `m_c = normalize(mu_c)`,
   `P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`. C112 changes exactly `mu_c, Sigma_c`
   (and `covs_raw` in the routed path); `LEBTController.build()` consumes
   `covs_raw[:n_old]` for `U_old`, `C_slow` and APG support confidence.
5. **Scale homogeneity.** `J Sigma J^T` is degree-2 homogeneous in the feature scale,
   like the cloud covariance; no gauge normalisation is introduced.
6. **Jacobian.** `J_c[i,j] = d(A_g(z)_i)/d z_j` at `z = mu_c`, computed with 64 row-wise
   `torch.autograd.grad` calls on a detached grad-enabled copy inside
   `torch.enable_grad()` (no parameter `.grad` side effects, no RNG).

Telemetry per boundary:

```
mu_innov    = ||mu_TL - mu_cloud|| / max(||mu_TL||, 1e-12)
cov_rel     = ||Sigma_TL - Sigma_cloud||_F / max(||Sigma_TL||_F, 1e-12)
trace_ratio = tr(Sigma_cloud) / max(tr(Sigma_TL), 1e-12)
```

`trace_ratio > 1` on real boundaries certifies the per-hop curvature dispersion the
hypothesis names; `trace_ratio = cov_rel = mu_innov = 0` falsifies/inerts it.

## 4. Mechanism path and code mapping

- `src/approach/h6_c112_tlgc.py` (new): `flag_enabled(cfg)` (flag
  `use_tangent_linear_closure` plus `GLIA_H6_C112=0` kill switch),
  `tangent_jacobian(map_fn, mu)`, `tangent_linear_moments(map_fn, mu, cov)`,
  `closure_innovation(...)`, `TLGStats`.
- `src/approach/bicyc_lebt.py`:
  - imports `h6_c112_tlgc`;
  - `_adapt_routed` (LEBT-active tasks): after the QMC cloud moments are computed, when
    the flag is on re-derive `(mu_tl, cov_tl)` from `old_means[c], old_covs[c]` and
    `A_g`; record innovation; write `mu_tl` and `cov_tl` into `means[c]`, `covs[c]`
    (via the unchanged `shrink_cov`), `covs_raw[c]`; emit `h6_c112_tlgc` through
    `_apg_emit` once per boundary;
  - `_adapt_unrouted_quadrature` (pre-LEBT tasks 1–4): same closure with `adapter` as
    the map; `covs_raw` keeps the official unwrapped semantics (not refreshed);
  - prints `[c112-tlgc]` per boundary.
- `src/approach/h6_invariant_ops.py`: appended-last dataclass field
  `use_tangent_linear_closure: bool = False`.
- `src/approach/glia61/config.py`: `use_tangent_linear_closure=True` on the registered
  `H6-AR` entry (Controller runs `--h6-variant H6-AR`).
- `tests/test_h6_c112_tlgc.py` (new): 7 CPU contract tests (V1–V7).

Untouched: official evaluator, `stage_config.json`, identity pins, B0,
`dataset_config.py`, loss weights, masks, adapter optimiser/scheduler, readout,
`covs_inverted` construction, prototype creation, task split/order.

## 5. Invariants

- Flag off ⇒ identical arithmetic on the stored state: no Jacobian call, no extra
  forward on the stored path, no RNG consumption, same tensors written.
- No task index / task-position / protocol literal / future information / old-sample
  replay / new parameter / threshold.
- Fail-closed on non-finite Jacobian, mean or covariance (`RuntimeError`; never
  silently writes NaN state).
- Device/dtype: inputs cast to float32 on their own device; local autograd graph freed;
  no global RNG touched.
- Protected files untouched; no Worker GPU training or GitHub push.

## 6. Verification contract

- Local AST + unit tests (CPU): `tests/test_h6_c112_tlgc.py` 7/7.
- Server CPU in a fresh exact-named directory per candidate/tag: base archive + overlay
  of this variant's payload, SHA256 per file (0 mismatches), remote AST rc=0, new tests
  7/7, 16-module related regression pass, remote dir removed.
- No GPU, no formal training in the Worker session (Controller-owned).

## 7. Predicted effects and falsification conditions

**P0 (10ep seed0):** at every boundary `t=1..9` (and `t=1..4` unrouted)
`c112_classes > 0`; if the map is nonlinear on class clouds `c112_trace_ratio_mean > 1`
and `c112_cov_rel_mean > 0` (closure non-inert). Expect all six signed deltas positive
and P0 coverage ≥ 8/10 with the parent's thin cells (t5, t9) not regressing.

**P3 (10ep seed0):** 19 boundaries (15 routed). If curvature dispersion is binding over
the longer hop chain, fragile cells t8/t13 (retention) and t14/t19 (late acquisition)
improve and P3 coverage is ≥ 16/20 with all three signed deltas positive.

**Long horizon:** the tangent covariance is compositional, so the closure bias does not
grow with hop count; expect smaller 30ep/200ep degradation than the parent (C074 30ep P0
`d_F_last −0.23`; 200ep P0 `d_A_last −0.16`, P3 9–10/20 terminal coverage).

**Falsification conditions**

1. Inert: on real boundaries `c112_cov_rel_mean < 1e-3` and `c112_mu_innov_mean < 1e-3`
   (map effectively affine on class clouds) — hypothesis untested/irrelevant on this
   stack.
2. Parity/determinism broken: flag-off state differs from parent, or extra RNG draw, or
   non-finite state.
3. Any negative signed delta, or coverage below the parent 10ep baseline (P0 < 8/10 or
   P3 < 16/20) at seed0, or any later-stage gate failure.
4. Active telemetry (`trace_ratio_mean > 1.05`, `cov_rel_mean > 0.05`) yet no change in
   the fragile cells nor in 30ep/200ep coverage.
5. Late double-descent: P0/P3 aggregates improve while P3 coverage falls.

## 8. Formal experiment plan (Controller-owned)

- Stage 10ep seed0: protocols P0 (T10) and P3 (T20), matched official B0; v3_strict
  (six signed deltas strictly > 0 and terminal coverage ≥ 8/10 P0, ≥ 16/20 P3).
- If passed, 30ep seed0 confirmation; then 200ep seeds [0,1] final acceptance.
- Diagnostics: `diag_counts` (`apg` non-zero, record emitted to APG JSONL),
  `c112_classes`, `c112_mu_innov_mean/max`, `c112_cov_rel_mean/max`,
  `c112_trace_ratio_mean/min/max`, per-task terminal delta vectors, `F_last`
  decomposition.
- Stop rule: any gate failure ends this candidate at that stage; no tuning; no extra
  seeds; Controller never reruns Worker-side.

## 9. Evolve context (failed reference C110, sibling C109)

C110 RGF failed 10ep catastrophically (P0 `−1.45/−1.40/−5.52`, cov 3/10; P3
`−2.00/−3.16/−33.08`, cov 4/20): an additive full-rank angular objective on raw
features overwhelmed the retention path. C109 SCC failed only P3 coverage (14/20; all
six deltas positive). C112 keeps both the loss and the CE/KD composition untouched; it
attacks a different, state-side source of protocol-length-dependent drift: the closure
rule that defines the transported old-class sufficient statistics.

## 10. Startup Read Manifest (abbreviated; full list in research_evidence.md)

Read before hypothesis formation: task JSON gates/postmortem, `RESEARCH_CONSTITUTION.md`,
`H6_CURRENT_ARCHITECTURE.md`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`,
`bicyc.py`, `pgq_state.py`, `lebt_controller.py`, `glia61/config.py`,
`h6_invariant_ops.py`, `official_metrics.py`, `run_h6_reset.py`.
Then read: C110/C109 evidence and archives, `RESEARCH_KNOWLEDGE.md`,
`mechanism_fingerprints.json`, `candidate_history.json`, C074/C101/C104 archives, and
the C107 TLGC design record in the cancelled worktree (`evolve_C107_01_5bced14c_g1`),
from which the closure rule and implementation were carried over and renamed C112.
The frontier summary was seen in the task JSON before the source review; the hypothesis
above was re-derived from the source paths and the raw C110/C109/C074 evidence.
