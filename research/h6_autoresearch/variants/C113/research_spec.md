# C113 — PVQ-FNIR: Functional-Nullspace Innovation Reinvestment (exact manual target)

Variant A (`variant_worktrees[0]`), candidate **C113**, task `evolve_C113_01_0077f7ca`
(generation 1), base `bcf041045a3cf692d1c5156a11b00e29fe0a0cf4`
(= C074 TTFC `3e2b5361` + harness sync `320acf09`; tree-identical to C111's parent).

Lineage: C015 → C074 TTFC → C101 PVQ (`08d06ee8`) → C111 FNIR (`bc059cba`, 10ep
seed0 six positive deltas / P0 8/10 / P3 15/20) → **C113 = exact re-delivery of the
binding manual target C111 PVQ-FNIR** on the current base.

Source of the manual target: request `MR-20261229T064436Z-849563`, branch
`brain/C111-PVQ-FNIR` @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b`
(`H6_PVQ_FNIR_BRAIN_DESIGN.md`, `H6_PVQ_FNIR_EXECUTOR_TASKBOOK.md`,
`src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py`).
The helper module is byte-identical to the Brain branch; production wiring, config
registration, telemetry and the extended unit tests are the same as the verified C111
port (`bc059cba`), unmodified.

## 1. Scientific problem and core hypothesis

H6-AR's only backbone-reaching acquisition objective on a LEBT/APG-active task is the
task-local linear-head cross-entropy on the **APG-routed** feature view
`features_cls = route_gradient(features, P)` (forward identity, backward multiplies
the CE feature gradient by `P`). On H6-AR the composite operator is
`P_eff = 0.25 P_APG + 0.75 (I − 0.5 Q_eff Q_eff^T)` (top-16 stored old-class
between-class directions, confidence-weighted `Q_eff`, `apg_blend=0.10`,
`apg_beta=1.0`), plus `(1+βK)^{-1/2}` activity attenuation and `free_gain·(I−UU^T)`
on the complement. The retention side is carried by the identity-path anchor
`L_new2old = MSE(D_g(z_new), z_old)` with `lambda_bi = 2.95`.

C101 PVQ (eval-only pooled two-view query readout) passed the 10ep screen and at
200ep showed a strongly positive relative-retention profile on top of a large
**immediate-acquisition deficit**: task decomposition `I = −1.00 / −7.34pp`,
`R = +1.22 / +7.55pp` (P0/P3, vs B0-H6WEIGHT). The training trajectory of PVQ is
bit-identical to C074, so the acquisition deficit is a training-side property of the
H6-AR stack.

**Core hypothesis (FNIR, unchanged from the manual target).** Part of the CE gradient
that APG suppresses is *functionally redundant for the stored old-class Gaussian
decision margins* yet *discriminative for the current task*. Reinvesting only that
component — confined to the APG-attenuated eigenspace, bounded by the suppressed
gradient budget, filtered by the generalized spectrum of the current-task empirical CE
Fisher against the local old-margin Jacobian Fisher, and masked per sample against
the raw CE descent direction — should recover late-task immediate acquisition on top
of the frozen C101 PVQ readout without touching KD, anti-collapse, heads,
adapters, LEBT masks, Gaussian transport or the readout.

The causal object is a **functional-sensitivity × current-Fisher decomposition of the
APG-attenuated CE gradient**; it is not CE/KD conflict surgery (C065/C099/C109), not a
new additive loss (C110 RGF), not a fixed-rank routing basis (C003/C016/C105), not a
boundary transport edit (C105/C106/C112), and not a readout/prototype edit
(C046/C053/C054/C071/C072/C074/C101).

## 2. Manual research requirements and compliance

`task.manual_research` is present with `binding: true`, `request_id
MR-20261229T064436Z-849563`, title
"C111 PVQ-FNIR — exact Brain branch bf657daa", verification anchors:

| Anchor | Required | Where present in C113 |
|---|---|---|
| config | `H6-AR-FNIR` | `glia61/config.py`: enabled on registered `H6-AR`, `H6-AR-FNIR` exact alias |
| files | `src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py` | both byte-identical to Brain `bf657daa` / verified C111 port |
| telemetry | `h6_functional_innovation` | emitted per profile batch and per-task aggregate from `bicyc_apg.Appr` |
| branch / commit | `brain/C111-PVQ-FNIR` @ `bf657daa` | cited here and in `scientific_fields.json` |

Requirement-by-requirement response (from the user text):

| Requirement | How C113 addresses it |
| --- | --- |
| Keep PVQ's long-horizon relative retention while improving late-task immediate acquisition, without sacrificing early tasks, increasing forgetting, or only optimizing P3. | C113 keeps C101 PVQ code and all retention objectives unchanged and adds the FNIR CE-gradient reinvestment only. Metrics are evaluated separately for P0 and P3; per-task diagonal/terminal/I/R/D are read from the Controller matrices. |
| Use C101-PVQ as the fixed base; do not re-prove PVQ as an independent candidate. | Worktree A ports C101 PVQ verbatim (`h6_c101_pvq.py`, `bicyc.py` eval branch, `bicyc_lebt_apg.py` PVQ telemetry, tests); the only mechanism flag beyond PVQ is `use_functional_innovation_reinvestment`. |
| Find where new-task effective information entering the shared representation is lost; design a training-side change complementary to PVQ. | FNIR acts on the APG-routed CE feature gradient at the shared 64-D feature tensor inside `bicyc_apg.Appr.train_backbone`; the readout is untouched. |
| Must distinguish acquisition repair, retention change, or mere trade-off shift. | FNIR telemetry (`h6_functional_innovation`: activation fraction, suppressed vs correction norm, generalized eigen spectrum, old/new Fisher trace/rank, route-match error, negative-sample fraction, old/new quadratic energies) plus Controller per-task `I_t/R_t/D_t` decomposition. |
| Avoid merging gradient conflict, basis drift and Gaussian transport into one unattributable module. | FNIR is one isolated operator on the CE-only feature gradient; it leaves the KD gradient, LEBT routing bases and transport state unchanged. |
| Do not simply raise CE weight, lower KD weight, or turn APG off. | `lambda_bi=2.95`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=1.0`, `beta=1.0`, APG operator/schedule unchanged; the correction is bounded by `||g_lost|| ≤ ||g_CE||`. |
| Pre-register failure signatures (a)–(f). | Listed verbatim as falsification conditions in §8. |
| Strict manual target rule: implement the exact manual target first; no tuning after a failed stage. | C113 is the exact C111/Brain implementation, byte-identical in algorithm files and tests, delivered on the current base. The prior C111 10ep screen (all six deltas positive, coverage 15/20) is recorded in §3 and in the shared postmortem; no coefficient, rank or threshold was tuned. |
| Promotion gates: 10ep/30ep seed0 and 200ep seeds 0/1 vs matched Official B0; no F_last or coverage degradation vs exact PVQ parent; Controller owns all formal runs. | §9 experiment plan; Worker runs no GPU training. |

## 3. Prior evidence on this exact algorithm (C111, 10ep seed 0)

C111 (`bc059bae313`) was run by the Controller at 10ep seed 0 vs matched Official B0:

| Protocol | d_A_last | d_A_inc | d_F_last | coverage | verdict |
|---|---:|---:|---:|---:|---|
| P0 (10 tasks x 10 classes) | +2.050 | +0.811 | +1.640 | 8/10 | pass |
| P3 (20 tasks x 5 classes) | +1.610 | +0.977 | +0.390 | 15/20 | **fail** (coverage P3 15/20 < 16/20) |

All six signed deltas are strictly positive; the only gate reason is P3 terminal
coverage 15/20. With coverage counted as terminal delta `D >= 0`, P3 uncovered cells
are `t5 (−0.2), t8 (−0.6), t13 (−3.4), t14 (−2.2), t19 (−3.6)` and `t10` is a tie
(`0.0`, counted covered); all other 14 cells are strictly positive. Relative to the
exact C101 PVQ parent 10ep run, FNIR changed aggregate means favourably
(C101: P0 +2.06/+0.828/+1.60, P3 +1.77/+0.965/+0.59) but **degraded several thin
cells** (P3 t5 +0.6→−0.2, t10 +1.2→0.0, t13 −2.4→−3.4, t14 −0.8→−2.2, t19 −3.0→−3.6),
turning the parent's 16/20 coverage into 15/20.

Diagnostic telemetry from that run (`diag_counts.json`, P0 / P3 means):

- `fnir_activation_frac = 1.0`, `fnir_fail_closed_frac = 0.0`,
  `fnir_negative_sample_frac = 0.0`, `fnir_route_match_rel ≈ 6.5e-8`,
  `fnir_apg_sym_err = 0.0` → the operator ran cleanly on every routed batch.
- `fnir_raw_norm_mean = 0.0328 / 0.0390`, `fnir_lost_norm_mean = 0.00249 / 0.00461`
  → APG attenuates ~7.6% / 11.8% of the CE feature-gradient norm.
- `fnir_old_rank_mean = 64.0` on both protocols (the stored old-class margin Fisher
  is **full rank**), `fnir_max_gen_eig_mean = 10.82 / 24.62`,
  `fnir_mean_gate_mean = 0.1167 / 0.0580`.
- `fnir_corr_norm_mean = 7.94e-5 / 2.17e-4` → the reinvested correction is only
  **0.24% / 0.56% of the raw CE gradient norm** (3.2% / 4.7% of the suppressed norm),
  with `fnir_corr_raw_cos_mean = 0.636 / 0.658`.

Reading (recorded as mechanism evidence, not as falsification): the operator is
active and well-conditioned, but the trace-normalised generalized gate over a
full-rank old Fisher concentrates most spectral mass below the gate, leaving a very
small correction; and APG's own suppression is only ~8–12% of CE gradient norm. The
10ep outcome is therefore an all-positive aggregate near-miss whose thin P3 cells did
not move in the intended direction. Per the shared do-not-repeat discipline and §5A,
C111 is **not** described as a falsified mechanism; C113 re-delivers the exact manual
target without tuning, and the sibling C114 (PVT) explores a genuinely different
training-side hypothesis.

## 4. Mathematical derivation (unchanged from Brain `bf657daa`)

Let `z ∈ R^S` (`S=64`), `y ∈ {0..C-1}`, `W ∈ R^{C×S}` the linear CE head
(`smoothing=0`), `p_i = softmax(W z_i)`.

```
g_i = W^T (p_i − e_{y_i}),        g_CE = (1/B) Σ_i g_i.
```

`route_gradient(z, P)` is identity forward and `grad @ P^T` backward, so the backbone
receives `g_routed = P^T g_CE`. With symmetric PSD `P = U diag(p_k) U^T`:

```
D_att = U diag((1 − p_k)_+) U^T,     g_lost = D_att g_CE.
```

Old-readout functional sensitivity: stored old classes have means `mu_c` and readout
precisions `Lambda_c = covs_inverted[c] = inv(norm_cov(shrink_cov(Sigma_c, 3)))`,
`u_c = mu_c/||mu_c||`, `m_j = mu_j/||mu_j||`, `q_j(u) = (u − m_j)^T Lambda_j (u − m_j)`.
For each old class `c`, nearest competitor `j(c) = argmin_{j != c} q_j(u_c)`; local
margin `m_c(u) = q_{j(c)}(u) − q_c(u)`, gradient at `u_c`
`∇_u m_c = 2 Lambda_{j(c)} (u_c − u_{j(c)})`, pulled back through normalisation:

```
J_c = (1/||mu_c||)(I − u_c u_c^T) 2 Lambda_{j(c)} (u_c − u_{j(c)}),
F_old = (1/C_old) Σ_c J_c^T J_c          (symmetric PSD).
```

Current-task empirical CE Fisher: `F_new = (1/B) Σ_i g_i g_i^T`.

```
Fb_old = F_old/tr(F_old),  Fb_new = F_new/tr(F_new),  R = Fb_old + I/S
A = R^{-1/2} Fb_new R^{-1/2} = Q diag(lambda_k) Q^T,   h_k = lambda_k / (1 + lambda_k)
g_corr = D_att R^{-1/2} Q diag(h_k) Q^T R^{1/2} g_lost          (outer D_att!)
g_corr ← g_corr · min(1, ||g_lost|| / ||g_corr||)
g_corr[i] ← 0  where  <g_CE,i, g_corr,i> < 0
g_CE,new = g_routed + g_corr   (temporary backward hook on the feature tensor)
```

`D_att` confines the correction to APG-attenuated axes; `||g_corr||_F <= ||g_lost||_F`;
`g_corr` is a detached constant at the feature tensor, so classifier-head,
distiller, adapter and KD/AC parameter gradients are untouched. Fail-closed to zero
correction on non-linear or smoothed head, non-finite routed gradient, non-symmetric
`P`, route mismatch (`> 2e-3`), zero Fisher traces, or any exception.

## 5. Mechanism path and code map

- `src/approach/h6_functional_innovation.py`: `old_readout_margin_fisher`,
  `empirical_ce_fisher`, `functional_innovation_reinvestment` (byte-identical to
  `brain/C111-PVQ-FNIR` @ `bf657daa`).
- `src/approach/h6_c101_pvq.py`: frozen C101 PVQ readout (verbatim from `08d06ee8`).
- `src/approach/bicyc_apg.py`: `_fnir_enabled`, `_fnir_old_fisher` (per-task cache
  invalidated at boundaries), `_fnir_accumulate`, `_fnir_apply_correction`; the hook
  is registered only when flag on, `t>0`, `features.requires_grad`, and the APG
  plastic route actually ran (`features_cls is not features` and
  `features_kd is not features`); hook appended to the existing `handles` list,
  removed in `train_backbone`'s `finally`; per-task aggregate emitted at task end.
- `src/approach/bicyc.py`: PVQ eval branch (`h6_c101_pvq.pooled_two_view_dist`,
  TTFC accumulators preserved); no FNIR code.
- `src/approach/bicyc_lebt_apg.py`: PVQ per-stage telemetry (`h6_c101_pvq`).
- `src/approach/glia61/config.py`: `H6-AR` carries
  `use_pooled_view_query_readout=True` and
  `use_functional_innovation_reinvestment=True`; `H6-AR-FNIR = dict(H6-AR)` alias;
  registry list updated.
- `src/approach/h6_invariant_ops.py`: two appended `H6InvariantConfig` flags.
- `src/approach/pgq_state.py`, `fsccl74/run_h6_reset.py`: `H6-AR-FNIR` registered in
  the QMC-GC variant map and seed/PGQ-diag allowlists.
- `tests/test_h6_functional_innovation.py` (11 tests, V1–V11), `tests/test_h6_c101_pvq.py`,
  `tests/test_h6_c074_ttfc.py`.

## 6. Invariants and safety properties

1. Flag off (or other variant) → parent arithmetic bit-for-bit; only `H6-AR` /
   `H6-AR-FNIR` carry the flag.
2. Correction is CE-only: `g_routed` unchanged for KD/AC parameter gradients; head,
   distiller, adapter, LEBT, transport, readout, optimizer, schedule unchanged.
3. `||g_corr||_F <= ||g_lost||_F <= ||g_CE||_F`; outer `D_att` prevents re-injection
   on APG-amplified axes; per-sample rows opposing raw CE are zeroed.
4. No task index, protocol branch, future information or new trainable parameters.
5. Fail-closed numeric reasons (`fnir_reason_code` 1..3), never raises into training.

## 7. Verification contract (Worker Stage 0, CPU)

- Python AST parse of every modified/new file.
- `tests/test_h6_functional_innovation.py`: PSD/permutation, finite-difference margin
  Jacobian, analytic CE gradient vs autograd, generalized filter boundedness and
  zero-Fisher fail-closed, identity-APG zero correction, attenuated-subspace
  confinement, budget/per-row masking, non-symmetric/route mismatch fail-closed,
  hook isolation (only CE contribution changes) and handle lifecycle.
- Related regression modules on CPU (16 modules, 112 tests) in a fresh independent
  server directory with per-file SHA256 verification.
- `H6-AR` vs `H6-AR-FNIR` config identity; PVQ flag stays active.

## 8. Falsification conditions (same signatures as taskbook)

- (a) `fnir_lost_norm_mean ~ 0` (no APG attenuation source).
- (b) `fnir_old_rank_mean ~ 64` and `fnir_mean_gate` / `fnir_corr_norm_mean ~ 0`
  (no low-sensitivity directions; observed at 10ep: rank 64, tiny correction).
- (c) `fnir_max_gen_eig` / `fnir_mean_gate ~ 0` (no novel directions).
- (d) `fnir_negative_sample_frac ~ 1` (CE safety mask removes corrections).
- (e) acquisition improves but retention degrades (F_last worse or coverage lost vs
  matched B0 or exact PVQ parent).
- (f) active correction (`fnir_active=1`, `fnir_corr_norm_mean > 0`) but no late-task
  immediate-acquisition `I_t` or coverage change.
- Any 10ep seed0 v3_strict gate failure (any signed delta <= 0, P0 coverage < 8/10,
  P3 coverage < 16/20); any later-stage gate failure per live `task.gates`.
- Any unintended gradient path (KD/AC/head/distiller/adapter/transport/readout) or
  task-index/protocol-specific behaviour.

## 9. Experiment plan (Controller-scheduled only)

- Stage 1: 10ep, seed 0, P0 and P3, `H6-AR` (identical to `H6-AR-FNIR`) vs matched
  Official B0, `v3_strict_screening_v3seed0`.
- Stage 2 (only if stage 1 passes): 30ep seed 0 P0/P3 confirmation.
- Stage 3 (only if stage 2 passes): 200ep seeds [0,1] P0/P3 final acceptance.
- Paired diagnostic against exact C101 PVQ parent cells when identities match (not an
  acceptance baseline); inspect `h6_functional_innovation` telemetry and per-task
  `I_t/R_t/D_t`, especially P3 t5/t8/t13/t14/t19 and P0 t5/t9.
- Stop at first failed gate; no tuning. Worker runs no GPU training.
