# Brain R325 — C017: dose-matched Fisher-aligned D-router consolidation

**Status: implementation prepared; remote validation and all training are pending.** No experiment was launched by Brain.
**Feature branch:** `brain/c017-fisher-profile`
**Parent research state:** R324 / C016 10ep screen at `b486b44`
**Candidate identity:** `h6_variant=C017` (one configuration-field difference from C016)
**Purpose:** test whether C016's predictive-Fisher importance should determine the LEBT old-space D-router protection allocation, while holding the total D-router trace fixed.

---

## 1. Why C017 follows C016

R324 gives C016 a credible 10ep signal on both registered protocols, but the evidence is not equally strong:

| Protocol | mean ΔA_last | mean ΔA_inc | mean ΔF_last | Screening interpretation |
|---|---:|---:|---:|---|
| P0 | +0.873 | +0.337 | −0.597 | A_last and A_inc clear their MDEs |
| P3 | +0.750 | +0.453 | −0.220 | A_inc clears its MDE; A_last does not; F_last is seed-variable |

The C016 source path contains a specific representational mismatch:

1. C016 builds `U_old` and `e_old` from the exact normalized BiCyc Mahalanobis predictive-Fisher geometry.
2. The old/new overlap `ov_old` compares current-task activity against that Fisher profile.
3. However, the LEBT old-space consolidation vector `ca_old`, which feeds `core`, `bridge`, `M_D`, and ultimately `P_D`, is still computed from covariance energy projected onto `U_old`.
4. The covariance-derived vector is also copied to `ca_energy` and consumed by the bidirectional-cycle weights `W_cyc`.

Thus C016 uses predictive Fisher to define the old-space axes and the overlap reference, but variance to decide which of those axes receive D-router protection. A high-variance direction can be weakly relevant to the classifier, while a lower-variance direction can be highly predictive for old-class decisions.

C017 tests one narrow hypothesis: **keep C016's predictive-Fisher coordinate system and overlap, but allocate the existing D-router protection budget according to predictive-Fisher importance rather than covariance energy.**

This is a correction inside H6's existing LEBT operator. It introduces no external controller, replay, pseudo-samples, task-position rule, or new learning stage.

## 2. Mathematical definition

Let:

- (U_F) be the C016 predictive-Fisher basis;
- (e^F_j) be the C016 normalized soft spectral profile returned with that basis;
- (e^C_j) be the covariance-energy profile projected into (U_F);
- (o_j) be the existing old/new overlap profile from `_overlap(e_cur_old, e_old)`;
- (w_{ca}), (floor_D), and (bridge_D) be the existing frozen LEBT parameters.

The C016 covariance-derived consolidation vector is

[
a^C_j =
\sigma\!\left(
\frac{\log e^C_j-\log\theta_C}{w_{ca}}
\right),
]

where (	heta_C) is the existing 90%-cumulative-energy threshold used by `_consolidation`.

C017 first applies the same `_consolidation` operation to the C016 Fisher profile:

[
\tilde a^F_j =
\sigma\!\left(
\frac{\log e^F_j-\log\theta_F}{w_{ca}}
\right).
]

The D-router's diagonal coefficient in the (U_F) basis is

[
m_j = floor_D
 +(1-floor_D)a_j(1-o_j)
 +bridge_D a_j o_j.
]

Therefore define

[
q_j=(1-floor_D)(1-o_j)+bridge_D o_j.
]

The C016 D-router trace is

[
\operatorname{tr}(P_D^{C016})
= S\,floor_D + \sum_j q_j a^C_j.
]

C017 selects one scalar logit shift (\delta) so that

[
a^{F,DM}_j =
\sigma\!\left(\operatorname{logit}(\tilde a^F_j)+\delta\right),
\qquad
\sum_j q_j a^{F,DM}_j = \sum_j q_j a^C_j.
]

The scalar is found by monotone bisection. Since every (q_j\ge0), the left side is monotone in (\delta); the matched solution is unique for a target strictly between zero and total weight. A scalar logit shift preserves the ranking of all Fisher directions.

C017 then uses (a^{F,DM}) as `ca_old` for the existing `core`/`bridge` computation and D-router construction. It keeps (a^C) as `ca_energy` for `W_cyc`.

**Key isolation property:** with `shared=False`, the trace of the C017 D-router equals the trace of the C016 covariance-profile D-router at the same build state, up to floating-point tolerance. C017 changes *where* the D-router protection is allocated, not the total D-router trace or the cycle-loss weights.

## 3. What changes and what does not

C017 is C016 plus exactly one config field:

`use_predictive_fisher_consolidation=True`

Unchanged: C016 Fisher calculation and normalized readout geometry; adaptive rank 2–12; soft spectral mask; old/new overlap; LEBT thresholds and widths; A router; bidirectional distillation and cycle losses; Gaussian transport; classifier/readout; APG; training schedule; optimizer; all protocol and seed settings.

The new pure helper `select_old_consolidation_profile` selects and validates the Fisher profile. `dose_match_unit_interval_mask` applies the scalar logit shift with optional nonnegative weights. The live LEBT path uses the exact D-trace weights (q_j) above.

The controller also fails closed if `GLIA_H6_VARIANT=C017` is requested but the predictive-Fisher router or C017 config flag is not actually wired into the live LEBT path. It fails closed if C017 is combined with shared or shuffled routing, R1, or ECAF/ECAF-R modes. These modes would bypass or alter the isolated D-router effect. The registered run must use:

- `GLIA_LEBT_SHARED=0`
- `GLIA_LEBT_SHUFFLE=0`
- `GLIA_LEBT_R1=off`
- all `GLIA_ECAF*` and `GLIA_ECAFR*` arms disabled

The experiment must not add these as candidate knobs; they are frozen-path assertions.

## 4. Live-path evidence required

For every eligible C017 LEBT build, starting at task 5 under the current P0/P3 onset, require:

- `old_basis_src=mahalanobis_predictive_fisher`
- `old_basis_geometry=l2_normalized_mahalanobis`
- `ca_src=predictive_fisher_profile_dose_matched`
- `ca_energy_src=slow_ca`
- `c017_fisher_dose_match=true`
- `mask_src=fisher_profile_dose_matched`
- `shared_effective=false`
- finite `old_basis_rank`, `old_basis_entropy`, `c017_logit_shift`
- finite pre/target/post weighted trace terms, with
  `abs(c017_d_trace_extra_post - c017_d_trace_extra_target) <= 1e-5`
- `P_D_trace` equal to `S*floor_D + c017_d_trace_extra_target` within numerical tolerance
- `ca_energy` and `W_cyc` remain covariance-derived
- no skipped LEBT build, covariance fallback, NaN, or non-finite statistic

The diagnostics now separately record `K90_old` (Fisher profile), `K90_old_energy` (covariance profile), `ca_src`, `ca_energy_src`, the C017 trace-matching terms, and `P_D_trace`.

## 5. Risks and falsifiers

- C016's Fisher profile is a prototype-probed, adaptive-rank soft profile, not an empirical Fisher over old images. C017 does not remove that limitation.
- If the Fisher profile's ranking is noisy or too concentrated, dose matching preserves the total D-router trace but cannot make the ranking correct.
- Equal D-router trace does not imply identical eigenvectors or identical per-direction learning effects; that redistribution is the mechanism under test.
- If C017 does not move P0/P3 metrics relative to C016 at 10ep, or the intended `ca_src` / trace diagnostics do not appear, it is not evidence that predictive importance is irrelevant until code-path activation is confirmed.
- If the live path passes but both protocols show no credible positive signal, do not advance C017 to 30ep. If one protocol fails screening, do not average it away with the other.

## 6. Executor taskbook

### Track A — finish the already-authorized C016 30ep stage

This is the earlier R324 follow-on authorization and must use the **unchanged C016 source identity**, not this C017 branch.

1. Rebuild/read the server's canonical registry before any launch.
2. Reuse the existing P0 B0-H6WEIGHT 30ep seeds 0/1/2.
3. The committed `research/BASELINE_REGISTRY.csv` at R324 has P0 B0-H6WEIGHT 30ep rows, but no P3 B0-H6WEIGHT 30ep rows. Check the live server registry. If P3 matched rows are absent, run the missing P3 B0-H6WEIGHT 30ep seeds 0/1/2 first. Do not substitute paper-default Official-B0 (`lambda_bi=5.0)) for the aligned `lambda_bi=2.95` comparator.
4. Run C016 30ep, P0 and P3, seeds 0/1/2, using the exact prior C016 source/manifest and frozen runner. Reuse all existing matched baselines; no 10ep reruns.
5. No C016 200ep is authorized. Return canonical metrics, paired deltas, per-task matrices, and plasticity/retention split for Brain review.

### Track B — validate C017 without contaminating C016

Use a separate worktree/check-out of `brain/c017-fisher-profile`. Do not merge this branch into `executor/h6-autoresearch` or change the C016 working tree. Record the exact feature-branch HEAD, clean state, source manifest, base config hash, resolved arguments, and actual differing knob keys.

**Stage 0 — code and config validation**

1. `python3 -m py_compile src/approach/h6_invariant_ops.py src/approach/glia61/config.py src/approach/lebt_controller.py tests/test_h6_invariant_ops.py`
2. `PYTHONPATH=src python3 -m unittest tests.test_h6_invariant_ops -v`
3. Assert `candidate_h6_config("C017")` differs from C016 in exactly `use_predictive_fisher_consolidation`; confirm `C016` still has this flag false and retains its previous arithmetic.
4. Assert the runner resolves C017 to the normalized official Bayes/Mahalanobis readout, `GLIA_LEBT_SHARED=0`, `GLIA_LEBT_SHUFFLE=0`, R1/ECAF modes off, and `lambda_bi=2.95`.
5. If any check fails, stop and preserve the failure. No training.

**Stage 1 — one integration diagnostic only**

6. Run exactly **P0 / 10ep / seed 0 / C017** using the frozen H6 runner. Reuse the existing matched B0-H6WEIGHT P0/10ep/seed0 baseline; do not rerun it. The candidate must have only `h6_variant=C017` as its candidate key. Keep `--normalize` and the existing normalized official readout; do not disable normalization or alter any other hyperparameter.
7. Inspect every eligible LEBT build's JSONL diagnostics. Check all conditions in §4, especially `shared_effective=false`, `mask_src=fisher_profile_dose_matched`, the runtime D-trace assertion, and unchanged covariance-derived `W_cyc`.
8. Recompute A_last, A_inc, F_last and P_w from the raw task-level matrix using the canonical evaluator. Confirm it agrees with `summary.json`.
9. Stop after this one diagnostic and return the exact run evidence to Brain. Do **not** launch the remaining five C017 10ep cells, C017 30ep, or C017 200ep until Brain reviews the live path and grants the next authorization.

### Evidence and reporting

Append-only. Keep R321/R322/R324 artifacts unchanged. Every run must include raw matrix, `acc_tag`, canonical metric output, per-task accuracy/forgetting, source manifest and code identity. Do not overwrite or relabel an attempt.

The acceptance protocol remains exactly P0 and P3. Seeds remain {0,1,2}. Formal acceptance remains per protocol and requires all three canonical mean inequalities at 200ep × 3 seeds. A 10ep screen is only an implementation/health/mechanism-activation screen.

**Current authorization boundary:** Track A C016 30ep as previously authorized; Track B C017 Stage 0 and exactly one P0/10ep/seed0 integration diagnostic. No C017 multi-seed screening, no C017 30ep, and no 200ep authorization in this taskbook.
