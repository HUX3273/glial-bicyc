# R367 — QMC-GC × C019 Orthogonal Fusion
**Status:** Brain implementation complete; awaiting Executor Stage 0 and staged experiment validation. No training has been run by Brain.  
**Branch:** `brain/r367-qmc-gc-c019-fusion`  
**Base:** `executor/h6-autoresearch` at `b2587831d63183e2b0b9ea3e6a747d5dcfca18d7` (R366 completion).

## 1. Research decision: fuse two empirically complementary 30ep families

This is not a rebranding of the R362–R366 decision-loss family. It combines two distinct, already implemented H6 mechanisms with positive 30ep evidence:

| Source | P0 30ep Δ(A_last, A_inc, F_last) | P3 30ep Δ(A_last, A_inc, F_last) | 30ep task coverage |
|---|---:|---:|---:|
| **C019** (R333; APG plastic channel identity) | **(+0.650, +0.159, −0.177)** | **(+1.823, +0.864, −0.330)** | Not reported in the R333 summary; must be recomputed from archived terminal rows if available, otherwise fusion candidate is judged afresh |
| **QMC-GC** (R344; deterministic Gaussian cubature closure) | **(+0.233, +0.158, −0.137)** | **(+1.727, +0.823, −0.373)** | P0 **6/10** (fails current 7/10); P3 **16/20** (passes 14/20) |

All deltas are against same-protocol, same-budget, same-seed `B0-H6WEIGHT`, `lambda_bi=2.95`, canonical `src/official_metrics.py`. C019's three metric directions were favourable on both protocols at 30ep (A_last/A_inc 3/3 seeds positive; F_last 2/3 lower). QMC-GC's aggregate means were favourable on both; its P3 coverage passed while P0 coverage did not.

**Important horizon caveat:** C019's 200ep result failed both accuracy metrics on both protocols (P0 ΔA_last/ΔA_inc = −0.077/−0.070; P3 = −0.387/−0.454), while improving F_last. Thus C019's 30ep gains are not assumed to persist to 200ep. R367 is a new composition and must earn its own evidence; no extrapolation from either parent.

Other 30ep history is not silently ignored: C002/C003/C004/C006 were screened in R205–R210, but the complete 30ep table shows mixed or weak outcomes (e.g. C003 P0 F_last +0.113 worse; C004 P0 inconclusive; C006 P3 inconclusive). R362–R366 JD/TAL/GBJD were 10ep-only and did not qualify as 30ep evidence. C020 was a 30ep protocol split and failed. No margin-preservation family is revived.

## 2. Complementarity and mathematical rationale

Let (g_{CE}) denote the backbone feature-gradient contribution from the classification/anti-collapse channel, and (g_{LEBT}) the feature-gradient contribution from LEBT's A/D transport and distillation terms.

C019 removes APG's plastic-channel preconditioner from the CE channel:
[
g_{backbone}^{C019}=g_{CE}+g_{LEBT},
]
instead of applying APG's feature-space operator to the plastic channel. In the measured H6 configuration, the APG effective operator was approximately
[
P_{eff}simeq 0.975I-0.375QQ^T,
]
which attenuated CE/anti-collapse updates in the old-class discriminative subspace. C019's purpose is acquisition-side release, not an old-class margin penalty.

QMC-GC independently changes only the task-boundary Gaussian transport estimator. For each stored class Gaussian `(mu_c, Sigma_c)`, it forms a deterministic whitened Sobol-normal design `Z`, maps `X_c = mu_c + Z L_cᵀ` through the task-local adapter `A_g`, and estimates mapped moments from `A_g(X_c)`. It regenerates the quadrature cloud from the stored Gaussian at each boundary (unlike PGQ, which persists the cloud). This is not a new training loss and does not change the optimizer or the adapter objective.

The composition therefore pairs:
- **plastic-channel release** (C019) in the backbone CE/anti-collapse gradient path;
- **deterministic distribution transport** (QMC-GC) in the old-class Gaussian state update.

These mechanisms are wired on separate paths: C019 selects `apg_mode=off`; QMC-GC creates `QuadratureState(mode=qmc_gaussian_closure)` and replaces only the Gaussian sample/moment update. LEBT A/D adapters, losses, `lambda_bi=2.95`, APG/LEBT onset settings, readout, data, seeds and official evaluator remain unchanged. The fusion is a hypothesis of complementary plasticity and memory-state fidelity, not a claim that their gains add linearly.

**Falsifiable prediction:** compared with QMC-GC, adding C019's APG identity channel should improve terminal acquisition coverage—especially the P0 task-level deficit—without sacrificing QMC-GC's P3 retention/coverage advantage. Compared with C019, adding QMC-GC should prevent any acquisition release from being purchased by a loss of old-class Gaussian-state quality. R367 succeeds only if the fused candidate independently passes all aggregate and per-task gates on both protocols.

## 3. Novelty / duplication screen

Explicitly excluded as repeats:
- R351 M0/M1/M2 all-seen decision-margin preservation (P3 harmful).
- R362/R363 joint decision objectives; R364 adapter cycle; R365 TAL; R366 group-balanced CE (all failed P3 at 10ep; none reached 30ep).
- R358/R359 geometry diagnosis and the unvalidated geometry-regularizer idea.
- C020/C021 posterior-space D anchors (C020 failed 30ep across protocols; C021 did not establish a cross-protocol win).
- C022/C023 angular D anchors (C022 30ep showed early-task/late-task asymmetry; C023 was stopped under the user-directed per-task rule).
- C019 and QMC-GC themselves are not being re-tested as controls: their exact existing 30ep run identities/results are historical parent evidence. Only the new fused variant is run.

No new literature sweep is needed before this implementation: the decision is driven by exact in-repository 30ep evidence and a code-path-orthogonal composition. The ICLR 2024 spurious-correlation work surfaced during a narrow scan but does not directly justify this particular fusion, so it is not used as a design premise. Do not repeat literature searches unless the fused results reveal a new bottleneck.

## 4. Implementation identity and exact delta

Candidate name: **`QMC-GC-C019`**.

Relative to `QMC-GC`, the candidate configuration differs in exactly one H6 field:
`disable_apg_routing: False → True`.
It retains `quadrature_state_mode="qmc_gaussian_closure"`.

Required wiring added:
1. `candidate_h6_config("QMC-GC-C019")` with QMC-GC settings plus `disable_apg_routing=True`.
2. `pgq_state.VARIANT_TO_MODE` maps the fused name to `qmc_gaussian_closure`; existing fail-closed checks for mode, seed, N/S, IUSM and adaptation strategy remain active.
3. `bicyc_lebt_apg.Appr` selects the identity APG path for both C019 and the fused variant and checks the config/runtime agree.
4. `run_h6_reset.py` injects the run seed and writes QMC-GC diagnostics for the fused variant.
5. A focused test asserts exact config difference and fail-closed quadrature validation.

No edits to QMC quadrature mathematics, C019 mathematics, losses, optimizer, adapter, covariance estimator, official readout, B0 or metrics.

## 5. Executor taskbook — staged validation

### Stage 0 — source/config/runtime validation only
On the exact R367 branch head:
1. Run focused tests:
   - `PYTHONPATH=src python -m unittest tests.test_h6_invariant_ops`
   - relevant `pgq_state` tests in the repository's existing test suite (discover the actual test module; do not assume a missing test filename).
2. Run the full test suite using the repository's established command.
3. Verify candidate registry contains `QMC-GC-C019` and runner accepts it.
4. Instantiate the approach with the fused variant and assert:
   - `self.apg_mode == "off"`;
   - `self.lebt_mode is True`;
   - `self._h6_cfg.disable_apg_routing is True`;
   - `self._pgq.mode == "qmc_gaussian_closure"`;
   - `self._pgq.N == 10000`, `self._pgq.S == 64`;
   - no PGQ persistent cloud is retained (`self._pgq.clouds == {}` for QMC-GC mode).
5. Runner-level audit: `GLIA_H6_RUN_SEED`, `GLIA_PGQ_DIAG_PATH`, and `GLIA_PGQ_EVAL_DIAG_PATH` must be set for this variant; the `Z_sha256` / quadrature seed must match QMC-GC for the same run seed and S.
6. Confirm `FROZEN_H6_EFF` hash unchanged, candidate run hash includes `GLIA_H6_VARIANT=QMC-GC-C019`, tree clean, no untracked code, and no changes to `src/official_metrics.py`.

Stop and return to Brain if any assertion fails. Do not launch training before Stage 0 passes.

### Stage 1 — 10ep screen (seed 0 only)
Run exactly two candidate cells:
- P0, 10ep, seed 0;
- P3, 10ep, seed 0.

Use `QMC-GC-C019`, N=10000, S=64, full covariance, Bayes, normalized official readout, `lambda_bi=2.95`; all other flags at the exact R344/C019 matched defaults. No margin arm, ASP/RAPG probes, RMAR, TAL, JD/GBJD, cycle, posterior/angular D objective, dose schedule, hyperparameter search or protocol-specific setting.

Pair with the already identity-verified protocol/budget/seed-matched `B0-H6WEIGHT` cells. Reuse exact existing baselines; do not rerun them.

**10ep gate (each protocol independently):**
- `A_last(candidate) > A_last(B0)`;
- `A_inc(candidate) > A_inc(B0)`;
- `F_last(candidate) < F_last(B0)`;
- strict terminal per-task coverage ≥70%: P0 ≥7/10; P3 ≥14/20.

If either protocol fails any condition, stop R367; do not run 30ep or tune in place. Preserve all outputs and return to Brain.

### Stage 2 — 30ep validation (only after both Stage 1 protocols pass)
Run exactly six candidate cells: P0/P3 × seeds 0/1/2, total 30ep per task. Pair each with the exact matched `B0-H6WEIGHT` baseline at same protocol/budget/seed. Reuse verified baseline identities; no baseline reruns.

**30ep gate (each protocol independently):**
- mean paired `A_last` > 0;
- mean paired `A_inc` > 0;
- mean paired `F_last` < 0;
- strict terminal per-task coverage ≥70%: P0 ≥7/10; P3 ≥14/20.

Use `src/official_metrics.py` canonical Eq.27 task×task matrix only. Report all three aggregate metrics, paired seed deltas, sample SD, per-task terminal deltas and coverage, `P_w=A_last+F_last`, `acc_tag`/matrix hashes, source/config manifests, run logs and mechanism activation/identity telemetry. No cross-protocol averaging.

If either protocol fails, stop. If both pass, return to Brain for a separate decision. **No 200ep is authorized by this taskbook.**

## 6. Prohibited changes
No hyperparameter search, no adjustment of N/S, no switch to PGQ persistent mode, no APG blend/dose modification, no protocol/task/epoch-conditioned logic, no task ID/future information, no old image replay, no new loss family, no shared Cholesky workaround, no B0/metric changes, no source cherry-pick from R362–R366. Keep historical branches and run assets untouched.
