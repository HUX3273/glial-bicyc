# R358 Section 8 — RAPG × LEBT Mechanism Diagnostic (Offline Analysis)

**Status:** `DIAGNOSTIC_COMPLETE`. Four authorized 30ep seed0 runs completed; no algorithm
math change, no tuning, no 200ep, no new candidate. Only default-off pure telemetry was added
to the source overlay. All failed attempts are preserved.

**Headline.** The telemetry does **not** support the two leading failure hypotheses. LEBT's
`P_A` routing *improves* A-fit (route gap ≈ −1.0 P0 / −0.69 P3 MSE; only ~12–13% of target /
learned residual energy lies in attenuated directions), so "P_A over-attenuation" is refuted
as the P0 bottleneck. Cross-model probe conflict exists (R_conflict ≈ 0.70 P0 / 0.62 P3), but
the current head still classifies most perturbed probes as their original current class
(70% / 59%) and only 12% / 9% of predictions change, so conflict alone is not semantic
error. The real protocol interaction is in **new-task acquisition**: after LEBT activation,
RAPG ON−OFF new-task delta is **+0.56 pp on P0** but **−1.01 pp on P3**, while old-task delta
is near zero on both; ON/OFF routing diagnostics are nearly identical. H3 is partially
supported at the outcome level but not via the hypothesized routing mechanism.

---

## 1. Identity and run matrix

Base algorithm identity: **R354 exact source `8cdc0575`**. Telemetry overlay:
`2e9e37d` (initial), `6efdc24e` (device-placement fix); all telemetry is env-gated
(`GLIA_R358_DIAG_PATH`) and default-off. Config hashes: ON `f4846639c9f1`, OFF
`c161a2f7f5f7`, identical to R354/R344 respectively. All four runs used seed 0, 30ep,
`--h6-variant QMC-GC`, `--margin-arm off`, official B0 background not rerun.

| Run | Protocol | RAPG | GPU | rc | elapsed | `acc_tag` SHA256 (12) | A_last | A_inc | F_last |
|---|---|---|---:|---:|---:|---|---:|---:|---:|
| D-P0-ON | P0 | ON | 1 (rerun) | 0 | 1833s | `dfb9ba86fb43` | 34.23 | 47.047 | 9.56 |
| D-P0-OFF | P0 | OFF | 1 | 0 | 2011s | `f608ddd9a15a` | 34.44 | 47.034 | 9.09 |
| D-P3-ON | P3 | ON | 2 | 0 | 3060s | `5768ca389a60` | 22.10 | 35.411 | 9.37 |
| D-P3-OFF | P3 | OFF | 3 | 0 | 2893s | `3baf28d989dc` | 22.13 | 35.476 | 10.00 |

**Identity verification (VERIFIED).**
- D-P0-ON/D-P3-ON `acc_tag` hashes and full matrices are **bit-identical** to existing
  R354 30ep seed0 ON runs (`dfb9ba86...`, `5768ca38...`). Telemetry therefore did not change
  training math/RNG/optimizer state.
- D-P0-OFF/D-P3-OFF hashes are bit-identical to R344 QMC-GC controls (`f608ddd9...`,
  `3baf28d9...`), confirming OFF did not activate probes.
- Env records confirm ON `GLIA_H6_A_SUPPORT_PROBES=on`, `GLIA_H6_ASP_GEOMETRY=mahalanobis`;
  OFF `=off`. ON produced 14,400 (P0) / 30,400 (P3) probe-semantic records; OFF produced none.

**Preserved failed attempts (append-only).**
1. Attempt 1 (all four cells, overlay `2e9e37d`): rc=1 at first boundary because CPU-captured
   feature pairs were passed to a CUDA adapter. Archived as `_ABORTED_device` run dirs,
   `r358_diag_attempt1`, `run_*_attempt1.log`; fixed by commit `6efdc24e`.
2. Attempt 2 (D-P0-ON on GPU0, overlay `6efdc24e`): rc=0 but `acc_tag=08c9254ec573`,
   diverging from the R354 reference at 28 cells (max 0.7 pp; backbone `kd` diverged first at
   task5 by ~4e-4). Archived as `R358S8_D-P0-ON_ABORTED_gpu0_nondet`,
   `r358_diag_attempt2`, `run_D-P0-ON_attempt2.log`; rerun on GPU1 matched exactly. Treated as
   GPU0 numerical nondeterminism, not a telemetry side effect (P3 ON on GPU2 matched, and
   both OFF runs matched their controls).

**Multi-GPU scheduling.** Per Executor policy, all four authorized cells were launched in
parallel on GPUs 0–3; the single identity rerun used GPU1 (the reference GPU). Analysis was
run concurrently with the rerun. No unauthorized extra runs were started.

---

## 2. Telemetry A — RAPG cross-model semantic consistency (ON only)

Readout contract: `f^-` = old model, Mahalanobis/NCM old readout (the existing RAPG
acceptance rule); `f^+` = current model backbone with **current task's trained CE head**
(local class space `0..nc−1`, mapped back to global labels by `+task_offset[t]`). For each
Top-32 candidate we recorded original label, perturbed image, old readout prediction/margin,
current-head predictions/margins on original and perturbed image, and perturbation norm.
14,400 P0 / 30,400 P3 records = 32 attempts × Σ old classes over all 9/19 boundaries.

| aggregate | P0 | P3 |
|---|---:|---:|
| R_conflict (old accepts AND current head still predicts original current class) / old-accepted | 0.697 (task range 0.654–0.775) | 0.619 (0.383–0.821) |
| current head correct on original x | 0.711 | 0.592 |
| current head correct on perturbed x' | 0.704 | 0.594 |
| prediction changed x→x' | 0.118 | 0.090 |
| mean Δm⁺ = m⁺(x',y)−m⁺(x,y) | −0.067 | −0.024 |
| mean old-class margin | 0.083 | 0.053 |

**Interpretation (H1).** R_conflict is high, i.e. many probes are old-model-accepted while the
current head still reads them as the original current class. But the current head remains
correct on ~70% (P0) / ~59% (P3) of perturbed probes, and perturbations rarely flip its
prediction (12%/9%); margin loss is small. Per task, P0 conflict does not rise monotonically
(0.66→0.70 over t1–t9, peak 0.775 at t4); P3 is variable (0.38–0.82). **Label: VERIFIED
descriptive conflict; H1 as a causal semantic-error mechanism is NOT ESTABLISHED.** Falsifier
needed: a controlled probe-semantics intervention that removes conflict and changes the
ON−OFF performance delta in the predicted direction. Direction A (continuous reliability
weighting / independent semantic acceptance) is **not** justified by this evidence alone.

---

## 3. Telemetry B — A-route fit error and spectral attenuation (all four cells)

For each boundary, on the same 256 current-task paired features: `E_A=MSE(A(z_old),z_new)`
(bare MLP), `E_A_g=MSE(A_g(z_old),z_new)` (routed), `E_route_gap=E_A_g−E_A`;
`R_atten_target=‖Δz(I−P_A)‖²/‖Δz‖²`, `R_atten_learned=‖r_A(I−P_A)‖²/‖r_A‖²`.

| cell | phase | E_A | E_A_g | route gap | R_atten_target | R_atten_learned |
|---|---|---:|---:|---:|---:|---:|
| P0 ON | pre-LEBT (t1–4) | 0.099 | 0.099 | 0.000 | 0.000 | 0.000 |
| P0 ON | post-LEBT (t6–10) | **1.080** | **0.084** | **−0.996** | 0.128 | 0.136 |
| P0 OFF | post-LEBT | 1.063 | 0.082 | −0.980 | 0.124 | 0.131 |
| P3 ON | pre-LEBT (t1–4) | 0.169 | 0.169 | 0.000 | 0.000 | 0.000 |
| P3 ON | post-LEBT (t6–20) | **0.894** | **0.208** | **−0.686** | 0.121 | 0.131 |
| P3 OFF | post-LEBT | 0.911 | 0.201 | −0.710 | 0.120 | 0.130 |

`P_A` post-LEBT: trace ≈40.4 (P0) / 41.2 (P3), effective rank ≈63.8 / 63.7 of 64, i.e.
low attenuation and near-full-rank projection. ON vs OFF differences are ≤0.02 MSE and
≤0.004 attenuation ratio.

**Interpretation (H2).** The required under-fitting signature (`E_A ≪ E_A_g` with high target
attenuation) is **not observed**: the sign is reversed (`E_A ≫ E_A_g`), and only ~12–13% of
target/learned energy is attenuated. The effect is not P0-specific (P0 route gap is actually
larger than P3). **Label: VERIFIED refutation of P_A over-attenuation as the P0 bottleneck.**
Direction B (adaptive migration spectrum) is **not** justified by this evidence. Falsifier
needed: a measurement showing `E_A_g − E_A > 0` with high `R_atten_target` specifically in
P0 post-onset; absent here.

---

## 4. Telemetry C — probe counts, sampling, rho

Post-LEBT ON means: P0 `rho_nominal=0.305`, `rho_actual_reference=0.220`, `kappa_rho=1.39`;
P3 `rho_nominal=0.391`, `rho_actual=0.272`, `kappa_rho=1.43`. Per-boundary `kappa` range:
P0 1.30–1.49, P3 1.25–1.58. Expected draws per accepted probe: P0 44.6–60.9 (max repeat
131–201); P3 24.9–53.1 (max repeat 75–162). `p(i|c)=1/(C_valid n_c)` was recorded per class
in `boundary_by_task.csv`. The code uses `rho_nominal` only; `rho_actual` and `kappa` are
reference quantities, not executed weights. **Label: VERIFIED** nominal weighting is ~1.4×
the accepted-count reference; **no causal conclusion** about performance follows (per
taskbook §8.8).

---

## 5. Telemetry D — loss decomposition and gradients (ON only)

Isolated deep copy of the final boundary adapter; no optimizer step, no live parameter or
BatchNorm state change. Post-LEBT means:

| cell | L_cur | L_probe | weighted_cur | weighted_probe | ‖g_cur‖ | ‖g_probe‖ | cos(g_cur,g_probe) |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 ON | 0.084 | 0.076 | 0.058 | 0.024 | 0.196 (median) | 0.477 | **−0.031 median** (range −0.089..0.201) |
| P3 ON | 0.208 | 0.165 | 0.124 | 0.066 | 0.516 | 0.633 | **+0.194 median** (range −0.047..0.552) |

P0 gradients are near-orthogonal/slightly negative; P3 are mildly cooperative. Per taskbook
rules, near-zero cosine means a Pareto projection may not filter probe updates; it does not
prove harm, and positive cosine does not prove semantic correctness. **Label: VERIFIED
descriptive; H3 mechanism not established.**

---

## 6. Canonical ON−OFF performance and protocol interaction

| metric (ON−OFF, seed0) | P0 | P3 |
|---|---:|---:|
| A_last | −0.21 | −0.03 |
| A_inc | +0.013 | −0.065 |
| F_last (lower better) | +0.47 (worse) | −0.63 (better) |
| terminal strict wins ON>OFF | 2/10 | 11/20 |

Stagewise probe-effect means (ON−OFF): P0 pre-LEBT row −0.026, post +0.052; P3 pre −0.088,
post −0.057. The **new-task** diagonal is the sharpest protocol interaction: P0 post-LEBT
new-task delta **+0.56 pp**, P3 post **−1.01 pp**; old-task delta is −0.028 (P0) and +0.015
(P3). Thus RAPG probes help P0 acquire new tasks while hurting P3 new-task acquisition after
LEBT onset, with little old-task effect. This is consistent with R357's multi-seed finding
(P0 probe A_last slightly negative / P3 positive, and P3 late new-task probe deltas negative).

**H3 verdict (PARTIALLY SUPPORTED at outcome level; mechanism NOT IDENTIFIABLE).** There is a
clear protocol-dependent RAPG effect, but ON/OFF differences in route attenuation, `P_A`
spectrum, and fit-error gap are negligible; the available telemetry does not show RAPG
changing LEBT routing. The interaction therefore lies elsewhere (probe objective/sampling
and optimization), not in the proposed route-coupling mechanism. Direction C needs a
single, explicitly derived internal modification plus a preregistered falsification test.

---

## 7. Required deliverables checklist

1. Four identity records: §1 and `outputs/identity.csv`, `outputs/manifest_*.json`.
2. Four canonical matrices: `outputs/canonical_matrices.json` (10×10 / 20×20); metrics §1.
3. Official three metrics and per-task ON/OFF deltas: §1, §6, `outputs/probe_effect_terminal.csv`.
4. Cross-model semantic stats: §2, `outputs/semantics_by_task.csv`, `outputs/semantics_by_old_class.csv`.
5. Route fit/attenuation: §3, `outputs/telemetry_bcd_by_task.csv`.
6. Probe counts/sampling/rho: §4, same CSV + `analysis_summary.json`.
7. Gradient norms/cosine/loss decomposition: §5, same CSV.
8. H1/H2/H3 support/counter/unresolved: §2, §3, §6; no new candidate proposed.

---

## 8. Decision handoff

- **H1 (semantic mismatch):** VERIFIED conflict, NOT established as cause. Direction A not authorized by evidence.
- **H2 (LEBT over-attenuation):** REFUTED by direct route-gap/attenuation measurement. Direction B not authorized.
- **H3 (RAPG×LEBT interaction):** outcome-level protocol difference VERIFIED; routing-coupling mechanism NOT IDENTIFIABLE. Direction C needs a derived mathematical form and a preregistered falsification experiment.
- No 200ep, no algorithm modification, no candidate implementation. Four authorized cells are complete; stop and return to Brain.

**Provenance note:** base algorithm `8cdc0575`; telemetry overlay `6efdc24e`; ON runs bit-identical to R354 references and OFF runs bit-identical to R344 controls, so the overlay is non-invasive.
