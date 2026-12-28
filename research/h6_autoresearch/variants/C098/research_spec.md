# C098 — GSG: gauge-consistent APG separability gate (research spec)

- **cid**: C098 (variant B, `variant_candidates[1]`, `variant_worktrees[1]`)
- **kind / task**: evolve `evolve_C097_01_943b0715` (generation 1)
- **base**: `66990c50ac4bf5587551da3dc63d6db2dc59eadd` (= C074 `3e2b5361` + harness sync)
- **parent lineage**: C074 TTFC (`3e2b5361`), failed reference C095 (`e8212189`), sibling C096 (`33bb31f1`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)
- **direction clue**: none followed (`followed_assigned_clue=false`); the task's direction label `D` is
  treated as a non-binding historical clue per §0.3.

## 1. Startup Read Manifest

| path (worktree-relative or snapshot) | category | read | note |
|---|---|---|---|
| `task` JSON (`evolve_C097_01_943b0715`, claim result) | constraint | full | gates, output_schema, C095 postmortem, sibling summary |
| `.../memory_snapshots/ms_418ac9b96628c46c/RESEARCH_CONSTITUTION.md` | constraint | full | immutable constraints |
| `.../H6_CURRENT_ARCHITECTURE.md` | source navigation | full | module map |
| `.../RESEARCH_KNOWLEDGE.md` | historical hypothesis | full | frontier, do-not-repeat, unresolved questions |
| `.../knowledge_archive/{C094,C095,C096,C045,C092,C074,C010,C012,C017,C049,C061,C062}.md` | raw evidence / history | partial (sections) | failed siblings + basis/mask families |
| `.../mechanism_fingerprints.json` (all 98 entries, condensed) | history index | full (condensed) | 7-field dedup |
| `.../candidate_history.json` | raw evidence | full | recent 10 candidates |
| `autoresearch-evidence`: `C094/C095/C096/.../10ep/per_seed/{P0,P3}/seed0/{acc_tag_matrix,b0_acc_tag_matrix}.json`, `result.json`, `diag_counts.json` | raw evidence | full for C094/C095/C096/C085; deltas+coverage for all 86 | per-task matrices recomputed |
| `src/approach/bicyc_lebt_apg.py` | source | full | `adapt_distributions` (the gate), `_current_operator`, `_install_apg_support_prior` |
| `src/approach/h6_invariant_ops.py` (28–267, 534–783, 1023–1169) | source | partial | `amap_separability_loss`, `amap_apg_separability_gain`, `apg_support_confidence` |
| `src/approach/bicyc_lebt.py` (1–1756) | source | full | `_distill_routed`, `_adapt_routed` |
| `src/approach/lebt_controller.py` (449–598, 695–1185) | source | partial | `build()`, consolidation/overlap, masks |
| `src/approach/bicyc.py` (285–781) | source | partial | official loss, eval, `shrink_cov`, `norm_cov` |
| `src/approach/glia61/config.py`, `fsccl74/run_h6_reset.py`, `fsccl74/run_b0_official.py` | source / protocol | partial/full | frozen config, launch args |
| `tools/autoresearch/{h6_guard,h6_rules,remote_runner,session_agent,native_agent,lifecycle}.py` | constraint | partial | forbidden patterns, diag_counts, schema |

Not read / missing: raw per-batch JSONL of C095 (not in the evidence bundle); server run logs;
`knowledge_archive/C085.md` increment (absent; its 10ep result was read from `autoresearch-evidence`).

## 2. Task context and failure evidence

Failed reference C095 (`e8212189`, MRAA-CC) and sibling C096 (`33bb31f1`, fixed-unit control): both
10ep seed0 `ALGORITHM_GATE_FAILED` on `coverage P3 seed0 15/20 < 16/20 (80%)` with six positive deltas
(C095 P0 +1.780/+0.742/+1.730 cov 8/10; P3 +1.690/+0.951/+0.700 cov 15/20; C096 P0 +1.860/+0.756/+1.750
cov 8/10; P3 +1.580/+0.941/+0.590 cov 15/20). The uncovered P3 tasks are t5/t8/t13/t14/t19 (margins −0.2,
−1.2, −2.2, −1.4, −3.8 pp) and P0 t5/t9 (−0.7, −2.0 pp). The two failure shapes are acquisition deficits
on the newest tasks (P0 t9 diag −2.0; P3 t14 diag −4.2, t19 diag −3.8) and relative retention deficits of
LEBT-era tasks (t8 diag +2.8 → terminal −1.2; t13 diag +3.0 → terminal −2.2).

**A direct telemetry observation on the same runs**: the APG separability gate reports
`exposure_gain = 1.0` and `apg_old_proj_eff = 0.5` at the late tasks (diag_counts, C095 P0/P3), while the
same runs' geometry records show the stored old-class SNR falling from 0.666 (t5) to 0.422 (t19) — the
gate is inactive exactly where the accumulated damage is largest.

## 3. Two tentative questions formed before reading history (anti-anchoring)

From the task observations and the source alone (before consulting frontier / postmortems):

- **Q1 (acquisition / anchor dose).** `L_new2old` is a raw-coordinate MSE pinned to the frozen teacher;
  its gradient dominates CE by ~10× on LEBT-active tasks and scales with the feature-scale gauge, which
  grows along the chain. (This became candidate C097 in this round; C098 does not touch the anchor.)
- **Q2 (APG gate units).** The APG exposure gate `exposure_gain = 1/(1+sep_loss)` multiplies the old-class
  protection strength. `amap_separability_loss` divides the **post-transport** between-class scatter `sbn`
  by the sum with the **pre-transport** within-class scatter `sw`. Because the transport dilates the stored
  Gaussians (~1.09–1.15× per hop), `sbn` is inflated relative to `sw` by a pure gauge factor, so
  `r_after = sbn/(sbn+sw) > r_before` and `sep_loss` clips to 0: the gate can only see *shape* damage that
  exceeds the dilation, and at late tasks it is silently switched off.

## 4. Hypothesis (C098)

**H-C098.** The APG separability gate is specified in mixed feature-scale gauges: it compares a
between-class scatter measured in the *transported* frame (`sbn`) with a within-class scatter measured in
the *pre-transport* frame (`sw`). Under the transport's per-hop dilation (`Sigma' = alpha^2 Sigma`,
`mu' = alpha mu`, `alpha^2 ≈ 1.145` per hop) `r_after` is inflated by `alpha^2` and `sep_loss` collapses
to 0, so the gate's intended release of APG old-class protection when the transport damages old-class
separability never fires at late tasks. Evaluating both ratios in a common gauge (using the transported
within-class scatter `sw'` in the post-transport denominator) makes `sep_loss` exactly invariant to pure
dilation and sensitive to the true SNR loss, restoring the gate along the chain.

**Mechanism.**

```
sb  = mean_c ||mu_c  - mean(mu)  ||^2      (old frame)
sbn = mean_c ||mu'_c - mean(mu') ||^2      (transported frame)
sw  = mean_c tr(Sigma_c)                   (old frame)
sw' = mean_c tr(Sigma'_c)                  (transported frame)
r_before = sb / (sb + sw);  r_after = sbn / (sbn + sw')
sep_loss = clip(1 - r_after / r_before, 0, 1);   exposure_gain = 1/(1 + sep_loss)
```

`sw'` is read from `self.covs[:old_n]` right after the transport write; `mu'` from `self.means[:old_n]`.
No data, label, task index, protocol literal or future information enters; the readout, the transport
write and every training loss are untouched — only the scalar `sep_loss` that drives
`apg_old_proj_eff = 0.5 * exposure_gain` inside `_current_operator` changes.

## 5. Historical basis and mechanism-level novelty (7-field check)

| candidate | object | difference from C098 |
|---|---|---|
| C009 (old, direction F) | introduced the gate `exposure_gain = 1/(1+sep_loss)` | C098 keeps the gate's formula and only makes its ratio gauge-consistent |
| C082 / C085 (GBLS) | gauge-fixed **cross-class covariance averages** (`C_slow` mean, `apg_support_confidence` `w_j`) | explicitly left the scalar ratio untouched ("normalising each class before averaging a scalar is a no-op"); C098 shows the *ratio* is not gauge-invariant because its numerator is transported and its denominator is not |
| C049 (FMRP) | replaced `ca_old/ov_old` profiles by Fisher-Rayleigh quotients | profile reallocation, not the separability gate |
| C091 (FSOR) | `ov_old` reference changed to full-support `v_old` | D-router overlap, not the APG gate |
| C087/C088/C089 | APG operator edits (subspace reserve / whitening / reliability gate) | modify the operator itself, not its scalar exposure gate |
| C074/C076/C082/C085 | readout / state fixes that passed 10ep | different objects; C085 is the closest thematic neighbour (gauge) but a different site and quantity |

No prior candidate touched `amap_separability_loss`, the `exposure_gain` gate, or the gauge of its ratio.

## 6. Mathematical derivation

Let the old frame be `(mu, Sigma)` and the transported frame `(mu', Sigma')`. Under a pure dilation of the
transported frame by `alpha > 0`: `mu'_c = alpha mu_c`, `Sigma'_c = alpha^2 Sigma_c`, so
`sbn -> alpha^2 sbn`, `sw' -> alpha^2 sw'`, and

```
r_after(alpha) = alpha^2 sbn / (alpha^2 sbn + alpha^2 sw') = sbn / (sbn + sw')   (invariant)
r_before       = sb / (sb + sw)                                                  (unchanged)
=> sep_loss is exactly invariant to alpha.
```

If the shape is preserved (`sbn/sb = sw'/sw`) then `r_after = r_before` and `sep_loss = 0`. If the
transport degrades the relative separability (SNR drop), `sbn/sb < sw'/sw` and `sep_loss > 0`; for a pure
between-class shrink `sbn = beta^2 sb` at fixed within-class scatter, `sep_loss = 1 - (beta^2 sb/(beta^2 sb + sw))/(sb/(sb+sw)) > 0`.

The parent mixed-gauge ratio instead gives `r_after = alpha^2 sbn/(alpha^2 sbn + sw)`, which for
`alpha^2 > 1` exceeds `r_before` whenever the shape is preserved or mildly damaged, so `sep_loss` clips to
0 and `exposure_gain = 1` (full protection) — the gate is disabled by the very dilation it should account
for. With the measured drift (`alpha^2 ≈ 1.145/hop`, SNR 0.666→0.422 over P3's LEBT era) the gauge-
consistent `sep_loss` at t19 is of order `1 - 0.422/0.666 ≈ 0.37` (bounded by the clip), giving
`exposure_gain ≈ 0.73` and `apg_old_proj_eff = 0.5 * 0.73 = 0.365` (vs 0.5): the composite APG projector
`P = 0.975 I + 0.025 P_APG − 0.375 exposure_gain Q diag(w) Q^T` releases roughly a quarter of the
old-class suppression at the late tasks (0.375 → ~0.27), while the onset task t5 keeps `sep_loss = 0`
(identical parent there). The bound `exposure_gain ∈ [0.5, 1]` and monotonicity in `sep_loss` are inherited.

## 7. Code mapping

- **new** `src/approach/h6_c098_gsg.py`: `ENV_FLAG="GLIA_H6_GSG"`, `flag_enabled(cfg)`,
  `separability_terms(old_means, new_means, old_covs, new_covs)`,
  `amap_separability_loss_gauge(...)`, `amap_separability_loss_legacy(...)` (diagnostic),
  `exposure_gain_from_sep(sep_loss, scale)`.
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_gauge_consistent_separability` appended last
  (default `False`).
- `src/approach/glia61/config.py`: `use_gauge_consistent_separability=True` on the `H6-AR` entry only.
- `src/approach/bicyc_lebt_apg.py` (`adapt_distributions`): keep the legacy call for the diagnostic field,
  compute `_after_cov = self.covs[:old_n].detach()`, and when the flag is enabled use
  `amap_separability_loss_gauge(old_mu, _after_mu, old_cov, _after_cov)` as the applied `_sep_loss`
  feeding `_hooks.amap_apg_separability_gain(_sep_loss)`; emit an `h6_c098_gsg` record (max-aggregated
  into diag_counts) with both sep losses, both gains, `gauge_excess`, and the four second moments.
- **tests** `tests/test_h6_c098_gsg.py` (7 tests).

## 8. Invariants

1. Flag off: `_sep_loss = _sep_legacy` exactly; parent arithmetic bit-identical.
2. Legacy helper reproduces `h6_invariant_ops.amap_separability_loss` to 1e-7.
3. Pure dilation invariance of the gauge-consistent sep_loss (exactly 0 when the shape is preserved).
4. Bounds `[0, 1]`; fail-open `0.0` on empty / mismatched / non-finite input.
5. `exposure_gain = 1/(1+sep)` in `[0.5, 1]`, monotone decreasing.
6. `FROZEN_H6_EFF` hash unchanged (`2d93f81d…b287`).
7. Telemetry numeric on every boundary (t≥1), so the declared effect counters exist on every cell.

## 9. Verification contract (CPU only, no GPU training)

- Local AST + import; `test_h6_c098_gsg` 7/7; related regression subset.
- Server CPU (fresh exact-named dir, base `git archive` + payload SHA256 0 mismatch, new tests + related
  regression, dir removed). No formal training, no GPU, no push.

## 10. Falsification conditions

1. **Inert**: `c098_gauge_excess <= 0.0001` on both protocols (the transported within-class scatter never
   exceeds the pre-transport one) → `sep_loss` identical to the parent and the hypothesis untested.
2. **Active but non-binding**: `c098_sep_gauge > 0.05` and `c098_gain_gauge < 0.95` on late tasks yet any
   of the six 10ep seed0 signed deltas `<= 0` or terminal coverage `< 8/10` (P0) / `< 16/20` (P3).
3. **Wrong direction**: the released protection at late tasks does not improve the acquisition cells
   (P0 t9, P3 t14/t19) or degrades retention (`F_last` or P3 t8/t13).
4. **Harmful**: consistent thin-cell regression vs the C074 parent profile.

## 11. Experimental plan (Controller-owned)

- 10ep seed0 P0/P3 `v3_strict` vs B0-H6WEIGHT. Read `c098_sep_legacy`, `c098_sep_gauge`,
  `c098_gain_legacy`, `c098_gain_gauge`, `c098_gauge_excess`, `c098_swn_over_sw` first; then per-task
  terminal deltas (acquisition t9 P0 / t14,t19 P3; retention t8,t13 P3). Pass → 30ep seed0 → 200ep [0,1].
  Any gate failure stops the candidate (no in-place tuning of the gate scale).

## 12. Risks / limitations

- Releasing APG protection at late tasks could cost retention (the protection exists for a reason);
  the gate's own design intent is that protection be released when separability is damaged, and the
  gauge fix only restores that intent.
- The effect is bounded by the clip: `sep_loss` cannot exceed 1, so `exposure_gain >= 0.5`.
- If the transport does not dilate the stored within-class scatter (swn ≈ sw), the mechanism is inert
  (falsifier 1).
