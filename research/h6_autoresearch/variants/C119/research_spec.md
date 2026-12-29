# C119 — RHA: Robust Huberized Anchor (bounded-influence anchor loss)

- **candidate_id**: `C119` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `419a499dfd09fdccf301caedefb2c968421d1193` (= C074 `3e2b5361` + harness `77ef5870b58a`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (nominal failed reference C117; sibling C118; see §2 for the
  §5B failure-class forensics: both are Controller-side EXPERIMENT_INCOMPLETE
  identity/plumbing failures, not algorithmic Gate verdicts and not crashes)

---

## 1. Scientific question and hypothesis

### 1.1 The unresolved scientific fact this candidate attacks

C074 (TTFC) passes 10ep seed0 (P0 8/10 `+0.767/+1.990/+1.740`; P3 16/20
`+0.924/+1.780/+0.680`) but fails 30ep (P0 `d_F_last -0.23`, coverage 7/10;
P3 14/20) and 200ep (P0 6/10, P3 9-10/20).  The 200ep diagnostic rerun of
C076 (same H6-AR lineage) decomposes this failure: the **immediate (diagonal)
accuracy collapses exactly on the LEBT-active tasks** and deepens with task
index and budget (P3 s0 diag delta t0-t4 ~ 0 -> t5 -3.2 -> t11 -15.2 -> t18
-22.4; P0 s0 t5 -1.2 -> t7 -5.7), while B0-H6WEIGHT stays flat.  At 10ep the
same mechanism is already visible as the recurring thin cells, all of which
are LEBT-active tasks: P0 t5 (-0.4) / t9 (-1.7), P3 t8 / t13 / t14 / t19.

### 1.2 Source-level cause: the backbone-reaching anchor is linear in the residual

On LEBT-active tasks (`t >= 5`) the backbone feature gradient has exactly two
channels (`bicyc_lebt._distill_routed` + `bicyc_apg._route_features`):

```
g_backbone = P^T (g_CE + alpha * g_ac)  +  (2 * lambda_bi / B) * J_Dg^T e_i
e_i = D_g(z_new_i) - z_old_i ,   L_new2old = (1/B) sum_i ||e_i||^2 = mean_i r_i
```

where `z_old = old_model(x)` is the frozen previous-task teacher, `D_g` is the
routed distiller (`D_g(x) = x + (D(x) - x) P_D`), and `r_i = mean_s e_{i,s}^2`
is the per-sample squared residual.  The MSE anchor's per-sample influence is
**linear in the residual norm** (`d L / d e_i = (2/B) e_i`): a heavy tail of
large-residual samples dominates the batch anchor gradient.

Those large-residual samples are precisely the samples whose new-model
features deviate most from the frozen old frame - the **acquisition-conflict
samples** where the new task needs plasticity.  Their pull is also the channel
by which the anchor's equal-dimension sufficiency conflict (z_new must remain
a function of z_old to satisfy D_g(z_new) = z_old exactly) drives the 200ep
diagonal collapse: with 3800 optimizer steps the linear pull on the tail is
integrated without bound, while the CE signal is rank-limited by the local
linear head (<= local_C directions) and attenuated by APG.

### 1.3 Hypothesis (RHA)

Replacing the linear MSE influence by a **concave, monotone, scale-free
Huberized surrogate** of the same residual - keeping the parent dose on the
bulk while capping the per-sample influence of the tail - reduces the
acquisition tax of the anchor on LEBT-active tasks without giving up the
anchor's retention protection:

```
s^2     = mean_i r_i                                    (detached batch scale)
rho(r)  = 2 * kappa * s^2 * ( sqrt(1 + r / (kappa s^2)) - 1 )
L_RHA   = mean_i rho(r_i),          kappa = 4 (fixed shape constant)
```

Because the parent `L_new2old` is the *only* KD term that reaches the
backbone features, changing its influence function changes the acquisition /
retention balance directly, while all other mechanisms (D/A parameter losses,
cycles, APG mask, LEBT transport, state write, readout) stay bit-identical.

**Why this is not a variant of an already-falsified family.**  No candidate in
C001-C118 changed the *shape / influence function* of the backbone anchor:
C030/C097 rescaled its units; C100/C102/C081 changed its metric; C020/C022/
C103/C094 changed its target; C051/C118 reweighted samples by support or
density; C065/C099/C109 projected the gradient; C064/C040 scheduled the scalar
dose; C083/C045/C050 changed the D bypass.  RHA is a per-sample robust
statistics mechanism (bounded influence, scale-free, monotone, bulk-preserving)
with its own observables (realized influence weight distribution and residual
tail concentration), independent of all of them.

**Cross-protocol argument.**  `rho` depends only on the *within-batch* residual
distribution (no task index, no protocol literal, no class count, no new
hyper-parameter; kappa = 4 is the fixed dimensionless saturation constant).
The dose is positively homogeneous of degree 2 in residuals, exactly like the
parent MSE, so `lambda_bi = 2.95` keeps its meaning on P0 and P3 and at every
budget.  The tail-capping fraction is a property of the residual distribution
itself, measured by telemetry on both protocols.

---

## 2. Historical evidence basis and §5B failure-class forensics

### 2.1 C117 / C118 are Controller-side EXPERIMENT_INCOMPLETE failures, not Gate verdicts

Direct inspection of `autoresearch-lifecycle/verify` and `reports/`:

- **C117 (AMOC, sha `de910c71261112facf23df2005eb93f4ed865781`)**:
  `reports/verify_10ep_C117.log` contains only two attempts (1 and 17), both
  exiting immediately with
  `[h6_verify] ERROR: working tree is not clean; refusing to measure uncommitted source`.
  No `verify/de910c712611/` artifact exists; no candidate Python traceback
  exists; no training step ran.  Classification (§5B): **infrastructure /
  identity-plumbing fault** (the experiment worktree
  `evolve_C117_01_d74004b2_g1` was dirty at dispatch), not a candidate crash
  and not an algorithm Gate failure.  The AMOC hypothesis is **untested**.
- **C118 (CSWR, sha `1ce95caf2ad88bc9982a4bdde00fe79f5f979dca`)**:
  `reports/verify_10ep_C118.log` shows attempts 1-3 rejected by the same dirty
  guard, attempts 4-5 ran the full 10ep verification on exp-worktree head
  `6d4909b98b80ee63e42c446edb8394108d9aca75` (= C118 candidate commit
  `b035a0aa` + two harness-sync commits `954b2af7`, `6d4909b9`; diff
  `6d4909..1ce95caf` in `src/approach`, `fsccl74`, `tests`, `research` is
  empty) and produced a complete canonical artifact, attempts 6-12 reused the
  cached artifact.  Raw canonical 10ep result of that artifact:
  P0 `d_A_inc +0.4544, d_A_last +1.290, d_F_last +1.490`, coverage 7/10;
  P3 `d_A_inc +0.0364, d_A_last +0.280, d_F_last -2.870`, coverage 12/20;
  `gate_verdict = ALGORITHM_GATE_FAILED` (P0 cov 7<8, P3 cov 12<16, P3
  F_last < 0).  The Controller record is `EXPERIMENT_INCOMPLETE (gate=None)`
  because the artifact identity hash does not match the Controller-expected
  identity for `1ce95caf` (harness-sync commits changed the hash).
  Interpretation: the formal verdict is an identity-plumbing fault, but the
  raw artifact for the same algorithm code is strong evidence that the CSWR
  density-ratio reweighting of the boundary-refit pairs damaged P3 retention
  (F_last -2.87 vs parent +0.68; coverage 12/20 vs parent 16/20).

### 2.2 Facts used for the design (verified in source and artifacts)

- C074 parent 10ep (verify/3e2b536147e6/result.json): P0 8/10
  `+0.7666/+1.9900/+1.7400`; P3 16/20 `+0.9240/+1.7800/+0.6800`; terminal
  deltas P0 `[4.2,0.9,3.4,1.6,3.7,-0.4,6.5,0.5,1.2,-1.7]`, P3
  `[1.0,2.0,1.0,1.6,5.2,0.6,7.2,2.0,-0.8,3.8,1.0,0.0,8.6,-2.6,-1.0,0.6,3.2,1.0,4.2,-3.0]`
  - every uncovered cell is a LEBT-active task (`t >= 5`).
- C074 30ep: P0 `+1.198/+1.360/-0.230` cov 7/10; P3 `+1.192/+2.410/+0.520`
  cov 14/20.  200ep: P0 cov 6/10, P3 cov 9-10/20; C076 200ep diagnostic:
  diagonal collapse on LEBT-active tasks deepening with t and budget.
- C116 (HIBR, raw 10ep STAGE_PASSED on `a2bf6297db95`): +1 refit epoch gave
  P0 `+0.9995/+2.0400/+1.8600` cov 8/10, P3 `+1.0157/+1.8700/+0.7700` cov
  16/20, i.e. a uniform improvement from *more effective optimization*; its
  plateau rule never fired (`c116_refit_stopped_early=0`).
- Source: `bicyc_lebt._distill_routed` default branch
  `L_new2old = F.mse_loss(z_old_hat, z_old)`; `z_old = old_model(images)`
  under `no_grad`; only `L_new2old` reaches the backbone features (`z_new`
  appears as `z_new.detach()` in `L_old2new`, in both cycle terms and in
  `L_pair`); `lambda_bi = 2.95`, `lambda_cycle = 2.0`.
- C117/C118 Stage-0 facts and C081/C082 outcomes (C081 SPMA 10ep coverage
  6/10, 14/20; C082 GBLS 10ep STAGE_PASSED 8/10, 16/20, 30ep failed P0
  d_F_last -0.33) show that anchor-metric changes and sample reweighting
  (C081, C118) are fragile, while small systematic changes that preserve the
  parent's bulk behaviour (C074, C101, C116) pass the razor-thin 10ep gate.

### 2.3 Novelty check (7-field mechanism fingerprint)

Closest neighbours and the exact differences:
- C030 / C097 (relative / scale-relative anchor units): change the *scalar
  units* of the anchor, keeping the linear MSE influence.  RHA is scale-free
  by homogeneity and changes the *per-sample influence shape*.
- C051 / C118 (support-relevance / density-ratio weights): reweight samples by
  a *data-dependent prior* (old-support cosine, density ratio).  RHA uses no
  density or support estimate: the weight is a deterministic function of each
  sample's own residual relative to the batch RMS residual.
- C100 / C102 / C081 (Bures / teacher-metric / P_D-metric anchor): change the
  quadratic form (metric) applied to the residual.  RHA keeps the Euclidean
  quadratic form on the bulk and only caps the tail.
- C065 / C099 / C109 (gradient conflict projection / MGDA / SCC): operate on
  the *direction* between the CE and KD feature gradients.  RHA is a
  per-sample loss-shape change inside the anchor term itself; no gradient
  projection, no cross-objective mixing.
- C064 / C040 (KD ramp / rank decay): scalar schedule of the whole KD dose.
  RHA is a fixed per-sample function (no schedule, no scalar).

---

## 3. Mathematical derivation

### 3.1 Parent anchor and its influence

With `B` samples and `S` feature coordinates, let
`e_i = D_g(z_new_i) - z_old_i in R^S`, `r_i = (1/S) ||e_i||^2 >= 0`.  The parent
anchor is `L_MSE = (1/B) sum_i r_i`, with feature gradient
`d L_MSE / d z_new_i = (2 / (B S)) J_Dg^T e_i`.  Its per-sample gradient norm
grows linearly with `||e_i||`: for a batch with one residual `K` times the RMS
residual, that sample contributes a fraction `K / (K + B - 1)` of the batch
gradient norm instead of its `1/B` share.

### 3.2 Huberized surrogate

Let `s^2 = mean_i r_i` (detached) and `kappa > 0` a fixed shape constant.  With
`t_i = r_i / (kappa s^2)`:

```
rho(r_i)  = 2 kappa s^2 ( sqrt(1 + t_i) - 1 )
L_RHA     = (1/B) sum_i rho(r_i)
d rho/d r_i = 1 / sqrt(1 + t_i)  in (0, 1]
d L_RHA / d z_new_i = (2 / (B S)) J_Dg^T e_i * w_i ,   w_i = (1 + r_i/(kappa s^2))^{-1/2}
```

Properties:
1. **Small-residual limit**: `rho(r) = r - r^2/(4 kappa s^2) + O(r^3)`, so
   `w_i -> 1` for `r_i << s^2`: the parent MSE dose is preserved on the bulk.
   At `r = s^2`, `w = (1 + 1/kappa)^{-1/2} = 0.894` (kappa = 4); for
   `r <= s^2` always `w >= 0.894`.
2. **Bounded influence**: `||d rho / d e_i|| = 2 ||e_i|| w_i <= 2 sqrt(kappa) s`
   (saturation at `2 * sqrt(kappa) * RMS`), instead of growing without bound.
3. **Positive homogeneity**: `rho(c r) = c rho(r)` for `c > 0` (degree 1 in r,
   degree 2 in residuals): the loss has the same units as the parent MSE, so
   `lambda_bi` keeps its scale meaning and the mechanism is protocol-invariant.
4. **Monotone / concave**: `rho' > 0`, `rho'' < 0`: all samples still receive a
   retention pull; only the marginal weight decays.
5. **Zero residual**: `rho(0) = 0`, `rho'(0) = 1`; an all-zero batch returns
   exact zero loss and zero gradient.
6. **kappa = 4** is the fixed outlier threshold in squared units (2x RMS in
   residual norm); it is not tuned on any protocol or budget.

### 3.3 Expected magnitude and sign

If residuals are homogeneous (all `r_i ~ s^2`), every sample gets `w ~ 0.894`:
a uniform ~10.6% dose reduction of the anchor - still bounded and mild.  If
the residual distribution is heavy-tailed (the hypothesized LEBT case), the
tail weight drops further while the bulk stays near 1, so the *direction* of
the anchor gradient rotates away from the conflict samples toward the bulk
(old-frame-consistent) samples.  Telemetry measures the realized distribution:
`rha_weight_mean`, `rha_tail_frac_mean` (share of residual energy above
`kappa s^2`), `rha_grad_tail_frac_mean` (share of the *weighted* gradient
energy above `kappa s^2`), `rha_res_mean`, `rha_res_max`.

---

## 4. Mechanism path and code mapping

| Step | File | Symbol / insertion point | Change |
|---|---|---|---|
| 1 | `src/approach/h6_c119_rha.py` (new) | `flag_enabled`, `huber_anchor_loss`, `Stats` | pure surrogate, telemetry accumulator |
| 2 | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_robust_huber_anchor` (appended last, default False) | config flag |
| 3 | `src/approach/glia61/config.py` | `candidate_h6_config("H6-AR")` | flag = True on H6-AR only |
| 4 | `src/approach/bicyc_lebt.py` | `Appr._distill_routed`, default (`_w is None`) branch of `L_new2old` | when flag on: `r = (z_old_hat - z_old).pow(2).mean(dim=1)`, `L_new2old, st = huber_anchor_loss(r)`, accumulate stats; flag off -> parent `F.mse_loss` bit-identical |
| 5 | `src/approach/bicyc_lebt_apg.py` | `post_train_process` after `super()` | emit one `h6_c119_rha` record per task via `_apg_emit` (write-only, wrapped in try/except) |
| 6 | `tests/test_h6_c119_rha.py` (new) | V1-V9 | CPU contract tests |

Not touched: `z_old`, `D_g`, `P_D`, `lambda_bi`, `alpha`, `L_old2new`, cycle
terms, `L_pair`, APG operator, LEBT masks, state write (QMC closure), readout,
optimizer/LR schedule, protected files.

## 5. Invariants

- Flag off (default config, legacy / any non-H6-AR variant, `GLIA_H6_RHA=0`):
  the parent `L_new2old = F.mse_loss(z_old_hat, z_old)` runs bit-for-bit; no
  accumulator is allocated and no telemetry record is emitted.
- Flag on: `L_RHA` depends only on `z_old_hat`, `z_old`; the scale `s^2` is
  detached (no gradient through the scale); no RNG; no state mutation; no new
  parameter; no task/protocol/class-count dependence.
- The other anchor branches (`_glia40` weights, C018 metric, C020 posterior,
  C022 angular) are untouched; RHA only replaces the plain default branch.
- Fail-closed: non-finite / empty / invalid-kappa residual returns the parent
  MSE value and sets `fallback=1` (never raises, never NaNs a healthy batch).

## 6. Verification contract (CPU, independent server copy)

- **V1** flag exists only on H6-AR; `GLIA_H6_RHA=0` disables; default / None /
  other variants report False.
- **V2** small-residual limit: for a tiny residual against a batch scale set
  by an outlier, `d loss / d r_small = 1/B` and the per-sample expansion
  `rho(r) = r + O(r^2/(kappa s^2))` holds; gradient wrt residual tensor e
  equals the parent MSE gradient in the small-r limit.
- **V3** positive homogeneity `rho(c r) = c rho(r)`.
- **V4** influence bound: `w_i in (0,1]`, strictly decreasing in `r_i`, and
  the gradient wrt a residual is bounded.
- **V5** heavy-tailed batch: outlier gradient share is strictly below its
  residual-energy share (`grad_tail_frac < tail_frac`); loss below MSE; bulk
  weight >= 0.89; sample count reported.
- **V6** zero residual -> zero loss and zero gradient.
- **V7** fail-closed: non-finite / empty / bad kappa -> parent MSE value and
  `fallback=1`.
- **V8** accumulator and telemetry record fields + per-task reset keeping the
  running total.
- **V9** source wiring (imports, flag gate, call, parent MSE retained,
  config enables on H6-AR only).

## 7. Falsification conditions

1. **Inert / miswired**: `rha_active == 0` or `rha_calls == 0` or
   `rha_samples == 0` on any cell; or the flag-off path differs from parent.
2. **No measurable effect**: telemetry active with `rha_weight_mean ~ 1` and
   `rha_tail_frac_mean ~ 0` (homogeneous residuals) and 10ep canonical vector
   identical to C074 within rounding.
3. **Harmful**: any of the six 10ep signed deltas <= 0, or coverage P0 < 8/10,
   or P3 < 16/20, or the LEBT-active thin cells (P0 t5/t9, P3 t8/t13/t14/t19)
   deteriorate relative to C074 with active telemetry.
4. **Retention loss**: `d_F_last` decreases relative to C074 by more than the
   acquisition gain (anchor too weak on the bulk).

## 8. Experimental plan (Controller-owned)

- Stage 1 screening: 10ep, seed 0, P0 and P3, matched frozen B0-H6WEIGHT,
  live `task.gates` (v4 dual-channel: six signed deltas > 0 and terminal
  coverage >= 8/10 P0, >= 16/20 P3).
- Stage 2 confirmation: 30ep seed 0 per `task.gates`; Stage 3: 200ep seeds
  [0, 1] per `task.gates` (real-time `stage_config.json` is authoritative).
- Mechanism observables to read first: per-task `h6_c119_rha` records
  (`rha_weight_mean`, `rha_tail_frac_mean`, `rha_grad_tail_frac_mean`,
  `rha_res_mean`, `rha_fallback_calls`), then per-task terminal deltas and the
  six canonical deltas / coverage.
- Promotion only by Controller gate; stop at the first failed stage; no tuning.

## 9. Manual research requirements

`task.manual_research` is absent in this task (no binding user requirements
this round); the Worker's own `task.user_requirements` is also absent.

## Candidate card body (marker for Controller)

`C119` (RHA) replaces the linear (MSE) influence of the backbone-reaching
anchor `L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2` by a concave,
monotone, scale-free Huberized surrogate `rho(r) = 2 kappa s^2 (sqrt(1 +
r/(kappa s^2)) - 1)` with detached batch scale `s^2 = mean_i r_i` and fixed
`kappa = 4`.  Bulk samples (`r <= s^2`) keep the parent dose within ~11%
(`w >= 0.894`); the per-sample gradient influence saturates at `2 sqrt(kappa)`
times the RMS residual, removing the heavy-tail dominance of
acquisition-conflict samples without changing any other loss, mask, state,
transport, optimizer or readout.  Training-side, protocol-invariant, no new
parameter or schedule.
