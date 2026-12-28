# C090 — SPTR: Support SNR-Preserving Boundary Transport Refit

- **candidate_id**: `C090` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9` (parent lineage C074 `3e2b5361`; `src/approach` identical to C074)
- **kind**: evolve (failed reference C087; sibling C088; parent C074)
- **manual research**: `MR-20261228T064421Z-c19005` (binding; RGC-APG implementation applies to Candidate A, but its causal/version-binding discipline and staged verification are adopted here)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

---

## 1. Scientific question and hypothesis

At every task boundary H6-AR transports the stored old-class Gaussians through
a freshly refit adapter map `A` (`bicyc_lebt._adapt_routed` after LEBT onset;
`bicyc_lebt._adapt_unrouted_quadrature` before onset). The adapter is fit by
MSE on current-task image pairs `(old_model(x), model(x))`; the stored
old-class support lies off those paired observations. The parent refit has an
affine mean-support anchor (`h6_affine_support`) but no term constraining how
the map's local Jacobian dilates the old-class covariance relative to the
between-class separation.

**Candidate B hypothesis (SPTR).** The recurring thin-cell/terminal-coverage
loss is partly caused by **differential covariance dilation of the boundary
transport map**: repeated nonlinear extrapolation stretches within-class
directions much more than class-mean separations, collapsing the old-class
between/within SNR. C076's 200ep diagnostics measured within-class scatter
growth ~13x against between-class scatter growth ~1.6x and old-class SNR
falling 0.63 -> 0.19. A one-sided, scale-free **support SNR-preservation
penalty** added to the boundary adapter refit — comparing the within-class
covariance pushforward dilation `s_w,c` estimated by Cholesky Gaussian probes
against the mapped stored-mean between-class dilation `s_b` — should prevent
excess within-class dilation while leaving the refit objective unchanged when
no relative dilation occurs.

```
s_b(A)   = ||A(M) - mean_c A(M_c)||_F^2 / ||M - mean_c M_c||_F^2
s_w,c(A) = mean_k ||A(mu_c + L_c eps_k) - A(mu_c)||^2 / ||L_c eps_k||^2
r_c      = s_w,c(A) / s_b(A).detach()
L_SNR    = mean_c [ relu(log r_c) ]^2
L_refit  = L_parent + lambda_snr * mean(z_new^2).detach() * L_SNR
```

with `L_c L_c^T = Sigma_c + jitter I`, antithetic deterministic Gaussian probes
`eps_k`, `lambda_snr = 0.5`, and `s_b` detached as the reference scale. When
`r_c <= 1` for every sampled class, `L_SNR = 0` and its gradient is zero, so
the parent refit arithmetic is unchanged; the penalty only acts when the map
dilates within-class covariance faster than the between-class scale. The
penalty is weighted by the current-task per-coordinate feature second moment,
making it dimensionless relative to the refit MSE as feature norms grow.

**Why this is not a variant of an already-studied mechanism.**

- C059 added a Gram shape penalty on `A(old_means)` (between-class geometry,
  scale-invariant, does not involve stored covariances or within-class
  dilation); SPTR uses the stored old-class covariances and targets the
  **within-class vs between-class dilation ratio (SNR)**.
- C042 removed `loss_ac` from the adapter refit (variance pressure from the
  anti-collapse term); SPTR does not touch `loss_ac` and acts on the transport
  map's support covariance geometry.
- C082/C085 GBLS gauge-fixed covariance traces in the LEBT/APG sufficient
  statistics *after* transport; SPTR constrains the transport map *during*
  refit.
- C043 pooled correlation shapes, C054 tangent-projected readout covariance,
  C058/C070 cycle closure, C069 centroid debias, C073 clean-view refit,
  C084 frame decomposition: none compares the within-class covariance
  pushforward to the between-class scatter scale.
- Candidate A (C089 RGC-APG) changes the CE+AC plastic-channel gradient
  operator by a reliability-gated metric congruence; SPTR changes the boundary
  adapter refit objective and therefore the old-class Gaussian state transport.

**Cross-protocol argument.** The penalty uses only stored old-class means and
covariances and current-task features at the boundary; no task index, class
count, protocol literal, epoch budget, or replay buffer enters. The ratio is
dimensionless and scale-free (global scaling of `A` cancels exactly). P3 has
twice as many boundaries as P0 (19 vs 9) and half the classes per task, so
per-hop dilation compounds more; controlling the per-hop SNR ratio is expected
to matter more on P3's long chain while using the same rule at 10/30/200ep.

---

## 2. Historical evidence basis

- Parent C074 (`3e2b5361`, base `a0337b1e`): 10ep seed0 STAGE_PASSED P0
  `+1.99/+0.767/+1.74` coverage 8/10; P3 `+1.78/+0.924/+0.68` coverage 16/20;
  30ep failed (P0 coverage 7/10, d_F_last -0.23; P3 14/20); 200ep failed two
  seeds (P0 A_last -0.16, coverage 6/10 & 6/10; P3 A_last +0.20, F_last +5.19,
  coverage 9/20 & 10/20). Thin cells: P0 t5/t9; P3 t8/t13/t14/t19.
- C087 AR-APG and C088 AQW both failed 10ep on coverage (P0 7/10 & P3 13/20;
  P3 15/20) despite all six signed deltas positive; both acted on the CE
  plastic gradient channel. This motivates Candidate B exploring a different
  channel (boundary transport covariance geometry).
- C076 200ep diagnostic: within-class scatter growth ~13x vs between-class
  ~1.6x; old between/within SNR 0.63 -> 0.19; feature norm 12.5 -> ~32;
  KD loss 1.34 -> 4.4; CE/KD feature-gradient ratio after APG 1.507 -> 0.873.
- C042 (remove `loss_ac` from adapter), C059 (Gram shape penalty), C082/C085
  GBLS (covariance trace gauge in LEBT/APG statistics), C043 (correlation
  pooling), C058/C070 (cycle closure), C069 (centroid debias), C073 (clean
  view refit), C084 (frame decomposition) are the nearest transport-family
  precedents; all are distinct from the within/between SNR-ratio penalty.
- Source facts (base `a0337b1e`): `_adapt_routed` lines 1226-1631 trains the
  adapter for `nepochs // 2` epochs on current-task pairs, uses
  `A_g = ctl.wrap(adapter, "A")`, then transports each old Gaussian via QMC;
  `_adapt_unrouted_quadrature` lines 712-856 does the same with raw adapter
  before LEBT onset; `old_means`/`old_covs` are cloned at the start of both
  loops; `_h6_affine_support_teacher` anchors only the old means.

---

## 3. Mathematical derivation

### 3.1 Definitions

Let `M = [mu_1; ...; mu_C]` be the stored old-class means (`C = n_old`), and
`Sigma_c` the stored old-class covariances (SPD after birth/transport
processing). For the current refit map `A`:

```
s_b(A) = || (A(M) - bar{A(M)}) ||_F^2 / ( || M - bar{M} ||_F^2 + eps )
```

For each sampled class `c`, with `L_c` the Cholesky factor of
`Sigma_c + jitter_c I`, `jitter_c = 1e-4 * mean(diag(Sigma_c)) + 1e-8`, and
deterministic antithetic probes `eps_k ~ N(0, I)`, `k = 1..2P` (`P = 4` pairs,
fixed local generator seed 1993, no global RNG use):

```
s_w,c(A) = (1/(2P)) sum_k ||A(mu_c + L_c eps_k) - A(mu_c)||^2 / ||L_c eps_k||^2
```

The per-probe ratio is exactly 1 for `A = identity` and exactly `alpha^2` for
a global scale `A(x) = alpha x`, which cancels in `s_w,c / s_b` (both scale by
`alpha^2`), so the penalty has no finite-probe bias on the no-dilation null.

### 3.2 Penalty

```
r_c = s_w,c(A) / max(s_b(A).detach(), eps)
L_SNR = mean_c [ max(0, log r_c) ]^2
L_total = L_parent + lambda_snr * mean(z_new^2).detach() * L_SNR
```

with `lambda_snr = 0.5`. The `relu` makes the penalty one-sided: contraction
(`r_c < 1`) is not penalized. Detaching `s_b` ensures the gradient reduces
excess within-class dilation rather than inflating between-class scale. The
feature-variance factor `mean(z_new^2)` (per-coordinate second moment of the
current-task target features) has the same units as the refit MSE, so
`lambda_snr` is dimensionless and the penalty strength scales with the target
feature scale across 10/30/200ep.

### 3.3 Properties

- **Null behavior**: if `A` preserves the SNR ratio (`r_c <= 1`), `L_SNR = 0`
  and its gradient is zero; the parent refit loss and trajectory are
  unchanged.
- **Scale invariance**: global scaling of `A` leaves `r_c` unchanged.
- **Bounded computation**: `A` is evaluated on all `C` old means (for `s_b`)
  plus `2P * min(8, C)` probes per batch; a deterministic rotating subset of
  at most 8 classes is used, so all classes are covered across batches.
- **Fail-open**: non-finite means/covs, Cholesky failure, or non-finite
  ratios skip the penalty for that batch and increment `c090_snr_skips`; no
  training crash and no silent replacement of the mechanism.
- **No versioned window**: statistics are computed from stored Gaussians and
  the current batch at the boundary refit step; no cross-batch cache exists.

---

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_c090_snr_transport.py` (new) | `flag_enabled`, deterministic antithetic `probe_eps_bank`, rotating `select_classes`, `snr_penalty` (s_b, per-probe s_w,c, detached reference, one-sided log-ratio penalty, stats). |
| `src/approach/bicyc_lebt.py` | Both boundary refit loops (`_adapt_unrouted_quadrature` and `_adapt_routed`) add the SPTR penalty before `loss.backward()` when the H6-AR flag is on; accumulate per-task stats and emit `h6_c090_snr_transport` telemetry via `_apg_emit` at refit end. |
| `src/approach/h6_invariant_ops.py` | Appended-last flag `use_support_snr_transport_refit: bool = False`. |
| `src/approach/glia61/config.py` | Enables `use_support_snr_transport_refit=True` on the stable `H6-AR` entry. |
| `tests/test_h6_c090_snr_transport.py` (new) | Flag/config, deterministic antithetic probes, rotating class selection, identity/global-scale null, dilation penalty and gradient, one-sided contraction, invalid/Cholesky fail-open. |

Telemetry: one `h6_c090_snr_transport` record per adapter refit with numeric
fields `c090_snr_steps`, `c090_snr_events`, `c090_snr_skips`,
`c090_snr_pen_mean`, `c090_snr_ratio_mean`, `c090_snr_ratio_max`,
`c090_snr_between_scale_mean`, `c090_snr_within_scale_mean`,
`c090_snr_classes_sampled`. Emitted to `apg_s<seed>.jsonl` so
`remote_runner.diag_counts` aggregates them.

---

## 5. Verification Contract

1. **V1 Config**: `candidate_h6_config("H6-AR").use_support_snr_transport_refit`
   is true; `flag_enabled` respects kill switch and returns false for `None`.
2. **V2 Probes**: `probe_eps_bank` deterministic, shape `[C, 2P, S]`,
   antithetic pairs `e`/`-e`; `select_classes` rotates deterministically,
   bounded by `min(8, C)` and covers all classes.
3. **V3 Null**: identity map yields `s_b = s_w = 1`, ratio 1, penalty 0; global
   scale `c I` yields ratio 1 and penalty 0 (exact scale invariance).
4. **V4 Activation**: anisotropic map that stretches off-separation directions
   yields ratio > 1, positive penalty, and non-zero gradient through the map
   parameters; contraction yields ratio < 1 and zero penalty (one-sided).
5. **V5 Fail-open**: fewer than two classes, non-finite covariance, or non-PD
   covariance returns `None` with `valid=0` instead of raising.
6. **V6 Integration**: AST parse of all changed/added files; server CPU
   unittest `test_h6_c090_snr_transport` plus related regression modules; no
   GPU training started by Worker.

---

## 6. Falsification conditions and experiment plan

**Falsifier.** If `c090_snr_events > 0` (mechanism active on the refit path)
but the 10ep seed0 P0/P3 screen has any of the six signed deltas <= 0 or
terminal coverage < 8/10 (P0) / < 16/20 (P3), the hypothesis is not supported
under the registered gate. If `c090_snr_events == 0` on a cell, the mechanism
is inert and the hypothesis is untested. If active telemetry shows
`c090_snr_ratio_mean` never exceeds 1 (no relative dilation), the premise of
the penalty is unsupported. A wrong-direction thin-cell regression is a
failure of the mechanism as designed.

**Formal plan (Controller-owned).** Per manual request
`MR-20261228T064421Z-c19005`, the immediate formal step is **10ep seed0 P0 and
P3 only** after CPU verification; no 30ep/200ep run is authorized in this
round. Canonical metrics are recomputed by `src/official_metrics.py` from raw
`acc_tag` matrices and compared with the protocol/budget/seed-matched official
B0. Mechanism observables to read first: `c090_snr_events`, `c090_snr_skips`,
`c090_snr_ratio_mean`, `c090_snr_ratio_max`, `c090_snr_between_scale_mean`,
`c090_snr_within_scale_mean`, `c090_snr_pen_mean`, per-task terminal deltas,
and coverage counts.

**Predictions.** P0: the penalty activates on boundaries where the adapter
stretches within-class covariance faster than between-class scatter
(`c090_snr_ratio_max > 1`); thin cells t5/t9 should not regress and coverage
should be >= 8/10 with six positive deltas. P3: 19 boundaries and 5 classes
per task give more opportunities for compounding dilation; ratio control
should help late-chain coverage (>= 16/20) with six positive deltas. Long
horizon: at 30ep/200ep the same dimensionless rule applies; if the SNR
collapse is a real long-horizon driver, cumulative within-class scatter and
coverage stability should improve; this is a prediction, not an authorized
run in this round.

---

## 7. Manual research requirements (`MR-20261228T064421Z-c19005`) — point-by-point response

1. **Do not conflate RGC window version with APG parent operator version; do
   not cache the window-install parent.** This requirement defines Candidate
   A's RGC-APG implementation; Candidate B does not introduce a windowed
   tracker or cache any parent operator. Its support-SNR statistics are
   computed at each boundary refit step from the currently stored Gaussians
   and the current adapter map, used in the same step, and discarded; no
   cross-batch state can go stale. The causal principle is adopted
   structurally: each refit step uses only state available at that step.
2. **Window update only produces immutable `(H,D,M,gamma)` and
   `tracker_version`.** Applies to A. B introduces no window state; its
   probe bank is immutable and deterministic (fixed seed, no global RNG).
3. **Per-batch live parent `P_t` and `H^{1/2}P_tH^{1/2}`.** Applies to A; B
   does not modify `P_t` or the CE plastic route at all, so there is no
   operator/version coupling to manage.
4. **Forward routing, backward probes and telemetry bind one batch snapshot.**
   Applies to A; B does not add any gradient hook or backward probe. Its
   telemetry is computed from the same local tensors (`old_means`, `old_covs`,
   `A_g`, `z_new`) used in the refit loss for that step.
5. **Current-batch stats only after optimizer.step() and APG state update.**
   Applies to A's tracker. B's penalty is part of the refit loss computed
   before the refit optimizer step (it shapes the adapter update itself), not
   a post-step online statistic; no batch's statistics are reused by a later
   batch.
6. **GitHub branch `candidate/RGC-APG-version-bound` HEAD `7ba9d087...`,
   implementation `2d73eb69...`, parent `3e2b5361`, 7 files, no merge/B0
   change.** A's branch was fetched read-only and ported onto worktree base
   `a0337b1e`; B is an independent candidate and does not modify or merge the
   RGC-APG code. No push performed.
7. **Version binding enforced in code/tests.** Implemented for A; B has no
   versioned operator. B's tests enforce null behavior, scale invariance,
   one-sidedness, gradient flow, and fail-open behavior.
8. **Modified file list.** A modifies the five manual files plus flag/alias
   wiring; B independently modifies only `h6_c090_snr_transport.py` (new),
   `bicyc_lebt.py`, `h6_invariant_ops.py`, `glia61/config.py`, and tests.
9. **Telemetry events/counters.** A emits `h6_rgc_*` with
   `rgc_version_mismatches` expected 0; B emits `h6_c090_snr_transport` with
   `c090_snr_events`, `c090_snr_ratio_mean/max`, `c090_snr_pen_mean`,
   `c090_snr_skips` (all `h6_*` records aggregated by `diag_counts`).
10. **Tests authored but unexecuted on GitHub; CPU tests first; 10ep seed0
    P0/P3 only; no 30ep/200ep authorization.** B's tests are executed on the
    server CPU in this round; formal GPU experiments remain Controller-owned;
    no 30ep/200ep requested.
11. **Candidate at engineering-validation stage.** Delivered as
    `IMPLEMENTATION_READY`; no GPU or gate claim.

---

## 8. Candidate card body marker

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Repeated nonlinear boundary transport dilates stored old-class within-class covariance faster than between-class scatter, collapsing old-class SNR and thin-cell readout margins; a one-sided support SNR-preservation penalty comparing Cholesky-probe within-class dilation s_w,c to mapped-mean between-class dilation s_b during the boundary adapter refit should prevent excess relative dilation without changing the refit objective when no dilation occurs.", "falsifier": "Inert if c090_snr_events=0 on a cell; otherwise active telemetry with any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or c090_snr_ratio_mean never exceeding 1 (no relative dilation observed), or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"c090_snr_events": 1, "c090_snr_classes_sampled": 1}} -->`
