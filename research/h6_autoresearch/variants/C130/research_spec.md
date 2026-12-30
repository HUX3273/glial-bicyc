# C130 SCTW — scale-consistent boundary transport write

## 0. Task context and scope

- Task: `evolve_C129_01_a9a7d379` (dual-variant bundle, variant A = `C129`,
  variant B = `C130`), generation 1, claim-time base tree
  `1777e158cfc149dffdb0fcc2ee85b1e460b0f959` (= C120 `98630fa47059` + harness
  sync).
- Failed reference: C128 SRDH (`443217c7f49f`, 200ep two-seed
  ALGORITHM_GATE_FAILED, coverage 6/10, 5/10 P0 and 10/20, 11/20 P3, all six
  signed deltas positive).  Sibling C127 R2V (`d28ebcdc2423`) failed the 10ep
  compliance guard (GUARD_FAILED, mechanism never executed).
- Base re-instatement (documented, not part of this candidate's scientific
  claim): C122 AVP (`4befe30fe9cf`, 10ep formal pass, 30ep Channel-B pass,
  200ep fail) is ported verbatim from `ar/C122-10ep` onto the C120 + harness
  worktree so that C130 is evaluated on the C122 10ep/30ep-passing lineage;
  the new mechanism below is the only difference claimed as C130's
  contribution.
- Manual research requirements: none (`task.manual_research` absent).
- Suggested direction clue: direction A (`a_map_continuity`, binding: false).
  C130 is a state-write / transport-geometry mechanism and does not follow
  the clue; the direction is chosen from the 200ep failure evidence.

## 1. Problem and source-level facts

The C122/C128 lineage fails the 200ep gate on a hop-growing newborn
acquisition deficit with a large retention surplus (C128 200ep: mean_R P0
+1.03, P3 +8.05; diagonal delta negative from the LEBT onset and deepening
with hops, -2.0 at t5 to -18.4 at t18 on P3 s0; healthy at 30ep).

Source facts (base `1777e158c`, read directly):

1. **Deployed readout.** `fsccl74/run_h6_reset.py:patch_eval_official()`
   replaces `bicyc_lebt.Appr.eval`; when `lebt_active` is true the deployed
   evaluation is `bicyc.Appr.eval`: L2-normalised Mahalanobis with C074 TTFC
   two-view averaging,

       d_c(u) = 0.5 sum_{v in {+,-}} (u_v^ - m_c^)^T P_c (u_v^ - m_c^),
       P_c    = inv(Sigma_c + 3 mean_diag(Sigma_c) I)     (bicyc.py:747-761),

   computed from the stored RAW covariance `Sigma_c` but applied to unit
   vectors.  `bicyc_lebt.Appr._evaluate_raw_gate` is dead code in the official
   runner.
2. **Per-class precision scale.** Because the quadratic form is evaluated on
   unit vectors while `P_c` carries the raw units `1/variance`, each class has
   an effective inverse temperature `1/(4 mean_diag(Sigma_c))`: a class with a
   larger stored covariance trace has a smaller precision and a broader basin
   in the argmin competition.
3. **Boundary write.** In `bicyc_lebt.Appr._adapt_routed` the old Gaussians
   are pushed through the routed map `A_g = x + (A(x)-x) P_A` by QMC-GC
   sampling (`_pgq.map_class`), re-estimated as
   `mu_new = mean(samples)`, `cov_raw_new = torch.cov(samples.T)`, shrunk and
   written to `self.covs[c]` and `self.covs_raw[c]` (base lines 1548-1650).
   `A_g` is near-identity on the complement of `P_A` (`floor_A = 0.15`), so
   the pushforward's trace change per class is not tied to the model's actual
   feature-scale change `r = E||z_new||^2 / E||z_old||^2` on the current
   task's data.
4. **Known per-hop dilation.** C082/C085 measured a per-hop covariance-trace
   dilation of ~1.09-1.10x per LEBT boundary; C126's forensic reading of the
   C074 200ep stored covariances reports newborn condition numbers ~395 at
   birth vs ~80 after classes age through the transport map (transport
   isotropises and rescales the old cohort while the newborn cohort is
   measured directly in the current feature scale).

## 2. Hypothesis (falsifiable)

**H_SCTW.** The hop-growing newborn acquisition deficit at 200ep is driven by
a *cohort precision-scale drift in the boundary transport write*: the stored
old-class covariances are pushed through the routed map `A_g` whose trace
change per hop is not tied to the model's actual feature-scale change `r`, so
over hops the old cohort's covariance trace (and therefore its readout
precision scale `1/(4 mean_diag)`) drifts away from the newborn cohort's,
which is measured directly in the current scale.  When the old cohort's
covariance is dilated relative to `r`, its precision is too small and its
basins too broad, so old prototypes capture newborn queries (C074 200ep
pgq_eval: newborn queries classified as old rise 13.4% -> 42-50% across
stages while old queries leak to newborn only 4-10%).  Forcing each boundary's
transported cohort trace to follow the measured `r` (one scalar gauge per
boundary, dead zone 5%) removes the composition drift at its source and
restores the cohort balance; the gauge is exactly 1 when the transport is
already scale-consistent, so the short-budget regime is a bit-identical no-op.

**Why this is not C046 / C082 / C085 / C126 / C112.**

- C046 equalised the readout precision *trace per class* at eval time
  (`P'_c = (tau*/tau_c) P_c`, destroying all per-class scale information) and
  failed 10ep (P0 6/10, P3 16/20).  C130 keeps per-class shapes and relative
  traces and acts on the stored state at the boundary, not at the readout.
- C082/C085 (GBLS) normalised covariances to unit trace *inside* the LEBT
  sufficient statistics (the slow-Ca mean and the APG support confidence);
  they never touched the stored covariances or the readout metric, and failed
  30ep (P0 7/10, P3 14/20).
- C126 tempered the newborn covariance spectrum at birth (failed 10ep:
  P0 5/10, P3 12/20); C130 never modifies the newborn cohort.
- C112 replaced the QMC closure by a tangent-linear (Jacobian) closure and
  failed 10ep; C130 keeps the QMC pushforward and only corrects the cohort's
  common trace scale against a measured data-side reference.

## 3. Mathematics

At a boundary (task t, `_adapt_routed`), with the adapter-refit pairs
`(z_old, z_new)` on the current task's images:

    r   = sum_b ||z_new,b||^2 / sum_b ||z_old,b||^2      (measured scale change)
    d_c = tr(Sigma_c^trans) / tr(Sigma_c^old)            for every old class c
    d   = (1/C) sum_c d_c                                 (cohort dilation)
    x   = log(d / r)
    g   = 1                                               if |x| <= delta
        = clip(exp(-sign(x) (|x| - delta)), 0.5, 2.0)     otherwise

with `delta = 0.05`, and the state write becomes

    Sigma_c <- g * Sigma_c^trans ,   Sigma_c^raw <- g * Sigma_c^raw,trans ,
    mu_c    unchanged .

Properties:

1. `|log(d/r)| <= 0.05 => g = 1` exactly: the write is bit-identical to the
   parent whenever the transport is already scale-consistent.
2. One scalar per boundary for the whole old cohort: class shapes, class
   means, relative traces across old classes and the newborn cohort are
   untouched; only the cohort's common precision scale is corrected
   (`P_c = inv(Sigma_c + 3 vbar_c I)` scales as `1/g`).
3. No task index, class count, protocol literal or fitted constant beyond the
   dead zone and the safety clip; `r` is measured from the model's own
   features on the current task's data (the same pairs the refit uses).
4. Direction: `d > r` (old cohort dilated relative to the feature scale)
   gives `g < 1` (shrink old covariances -> larger old precision -> narrower
   old basins -> newborn wins more); `d < r` gives `g > 1`.
5. No training-path change: the mechanism acts only on the stored state
   written at the boundary, hence on `covs_inverted` and on the LEBT
   within-class statistics derived from `covs_raw`.

## 4. Mechanism path and code mapping

New module `src/approach/h6_c130_sctw.py`:

- `flag_enabled(cfg)` (`use_transport_scale_consistency`, `GLIA_H6_SCTW=0`
  kill switch), `reset_task(owner)`, `accumulate_pairs(owner, z_new, z_old)`,
  `accumulate_class(owner, tr_new, tr_old)`, `feature_scale_ratio`,
  `cohort_dilation`, `gauge_of(dilation, r)`, `compute_gauge(owner)`,
  `telemetry_record(owner, task)`.

Wiring in `src/approach/bicyc_lebt.py`:

- `from approach import h6_c130_sctw`.
- `pre_train_process`: reset the per-boundary accumulators (flag-gated).
- `_adapt_routed`: compute `_sctw_on`; in the refit loop's `epoch == 0`
  accumulate the pair feature norms; in the state-write loop accumulate
  `tr(cov_new)` and `tr(old_covs[c])` per class; after the loop compute the
  gauge, rescale `self.covs[:n_old]` and `self.covs_raw[:n_old]` by `g` when
  `g != 1`, and emit one `h6_c130_sctw` record through `self._apg_emit`.

Config: `H6InvariantConfig.use_transport_scale_consistency: bool = False`
(appended last); `glia61/config.py` H6-AR entry sets it `True` (H6-AR only).

## 5. Invariants

- Flag off, legacy variants and pre-LEBT paths: bit-identical to the parent.
- Means, relative covariance shapes, class counts and the newborn cohort are
  untouched; only a single scalar per boundary multiplies the old cohort's
  covariances and covs_raw.
- Telemetry is diagnostic only; failures are caught and printed.

## 6. Verification Contract (CPU, tests/test_h6_c130_sctw.py)

- T1 flag gating (H6-AR only, env kill switch, None/other variants False).
- T2 gauge law: exact 1 inside the dead zone; soft-threshold log law outside;
  safety clip; invalid inputs -> 1.
- T3 accumulators: pair scale ratio r, cohort dilation d, invalid entries
  ignored, empty state -> 0.
- T4 `compute_gauge`: exact no-op when `d == r`; shrink when dilated; inflate
  when the feature scale grew more; cohort rescaling preserves shape and
  scales traces by g.
- T5 telemetry numeric fields.
- T6 source wiring (import, reset, pair accumulation, class accumulation,
  gauge computation/application, emission, config, dataclass).

## 7. Falsification and failure conditions

- Inert/miswired: `sctw_active == 0` or `sctw_classes == 0` on any cell, or
  the flag-off path differs from the parent.
- Untestable: at 200ep `sctw_applied == 0` on every boundary (transport is
  already scale-consistent; no drift to correct).
- Premise false: at 200ep `sctw_applied == 1` with `sctw_gain` materially
  different from 1 but the newborn diagonal delta profile on LEBT-active late
  tasks does not improve relative to the C122/C128 base.
- Harmful: any of the six 10ep signed deltas <= 0, or 10ep coverage P0 < 8/10
  / P3 < 16/20; or retention collapse at 30ep/200ep without a coverage gain.

## 8. Experiment plan (Controller-scheduled; Worker runs no GPU training)

- Stages: 10ep seed 0, 30ep seed 0, 200ep seeds [0,1], H6-AR variant, gates as
  in `task.gates`.
- Read first: `sctw_active`, `sctw_classes`, `sctw_r`, `sctw_dilation`,
  `sctw_log_dev`, `sctw_gain`, `sctw_applied` (max over boundaries per cell).
- Success signature at 200ep: `sctw_applied == 1` with `sctw_gain < 1` on
  late boundaries (old cohort dilated) and the late-hop newborn diagonal
  delta moving toward zero, lifting terminal coverage toward P0 >= 8/10 and
  P3 >= 16/20 while keeping all six signed deltas positive.
- Stop/fail: any 10ep/30ep gate failure, or no newborn diagonal change with an
  applied gauge.

## 9. Risks and side effects

- If the old cohort is *contracted* relative to `r` (`g > 1`), the correction
  broadens old basins (more retention, less newborn competitiveness); the
  direction is set by the measured `d/r`, not assumed.
- The dead zone (5%) and clip ([0.5, 2]) bound the perturbation; the gauge is
  a single scalar per boundary and leaves all class geometry intact.
- Rescaling `covs_raw` also rescales the LEBT within-class statistics
  `S_w` derived from it, consistent with the readout metric.
