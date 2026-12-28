# C097 — SGNA: feature-scale-gauge-normalised stability anchor (research spec)

- **cid**: C097 (variant A, `variant_candidates[0]`, `variant_worktrees[0]`)
- **kind / task**: evolve `evolve_C097_01_943b0715` (generation 1)
- **base**: `66990c50ac4bf5587551da3dc63d6db2dc59eadd` (= C074 `3e2b5361` + harness sync)
- **parent lineage**: C074 TTFC (`3e2b5361`), failed reference C095 (`e8212189`), sibling C096 (`33bb31f1`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)
- **direction clue**: none followed (`followed_assigned_clue=false`); the task's direction label `D` is
  treated as a non-binding historical clue per §0.3.

## 1. Startup Read Manifest

| path (worktree-relative or snapshot) | category | read | note |
|---|---|---|---|
| `task` JSON (`evolve_C097_01_943b0715`, claim result) | constraint | full | gates, output_schema, postmortem of C095, sibling summary |
| `autoresearch-lifecycle/memory_snapshots/ms_418ac9b96628c46c/RESEARCH_CONSTITUTION.md` | constraint | full | immutable constraints |
| `.../H6_CURRENT_ARCHITECTURE.md` | source navigation | full | module map |
| `.../RESEARCH_KNOWLEDGE.md` | historical hypothesis | full | frontier, do-not-repeat, unresolved questions |
| `.../knowledge_archive/C094.md`, `C095.md`, `C096.md`, `C045.md`, `C092.md`, `C074.md` (excerpts), `C010.md`, `C012.md`, `C017.md`, `C049.md`, `C061.md`, `C062.md` | raw evidence / history | partial (sections) | failed siblings and mechanism-family precedent |
| `.../mechanism_fingerprints.json` (all 98 entries, condensed table) | history index | full (condensed) | 7-field dedup |
| `.../candidate_history.json` | raw evidence | full | recent 10 candidates |
| `autoresearch-evidence` branch: `C094/C095/C096/C074/C085/C086/.../10ep/per_seed/{P0,P3}/seed0/{acc_tag_matrix,b0_acc_tag_matrix}.json`, `result.json`, `diag_counts.json` | raw evidence | full for C094/C095/C096; deltas+coverage for all 86 candidates | per-task matrices recomputed locally |
| `src/approach/bicyc_lebt.py` (L1–1756) | source | full | `_distill_routed`, `_adapt_routed`, `create_distributions`, `eval` |
| `src/approach/bicyc_lebt_apg.py` | source | full | `_current_operator`, `adapt_distributions`, `post_train_process` |
| `src/approach/bicyc_apg.py` (1–640, 815–1102) | source | partial | `train_backbone`, `_route_features` |
| `src/approach/lebt_controller.py` (1–130, 449–598, 695–1185) | source | partial | `build()`, `_hypergraph_basis`, `_consolidation`, `_overlap` |
| `src/approach/h6_invariant_ops.py` (28–267, 534–783, 1023–1169) | source | partial | `whitened_centers_fisher_basis`, `build_full_discriminative_basis`, hooks |
| `src/approach/bicyc.py` (1–120, 285–781) | source | partial | official distill loss, `eval`, `create_distributions`, `shrink_cov` |
| `src/approach/h6_c074_ttfc.py`, `src/approach/h6_affine_support.py`, `src/approach/pgq_state.py` (1–120, 277–430) | source | partial | TTFC readout, affine teacher, QMC state |
| `src/approach/glia61/config.py` | source | full | FROZEN_H6_EFF, H6-AR entry |
| `fsccl74/run_h6_reset.py` (launch args), `fsccl74/run_b0_official.py` (B0-H6WEIGHT args) | source / protocol | partial | actual training budget and loss weights |
| `tools/autoresearch/{h6_guard,h6_rules,remote_runner,session_agent,native_agent,lifecycle}.py` | constraint | partial | forbidden patterns, diag_counts aggregation, schema |
| `_controller_wt/tools/autoresearch/reference/b0_10ep.json` | raw evidence | full | B0-H6WEIGHT reference |

Not read / missing: raw per-batch JSONL of C095 (not in the immutable evidence bundle, as already noted by
C094/C095 postmortems); server run logs; `knowledge_archive/C085.md` increment (absent — C085 has no
increment record in the snapshot; its 10ep result was read directly from `autoresearch-evidence`).

## 2. Task context and failure evidence (what this round must explain)

Failed reference **C095** (`e8212189`, MRAA-CC) and sibling **C096** (`33bb31f1`, fixed-unit control) both
failed the 10ep seed0 `v3_strict` screening gate on the same single reason
`coverage P3 seed0 15/20 < 16/20 (80%)` with all six signed deltas positive:

| candidate | P0 d_A_last / d_A_inc / d_F_last | P0 cov | P3 d_A_last / d_A_inc / d_F_last | P3 cov |
|---|---|---|---|---|
| C074 parent (TTFC) | +1.99 / +0.767 / +1.74 | 8/10 | +1.78 / +0.924 / +0.68 | 16/20 |
| C094 (MRAA) | +1.86 / +0.756 / +1.75 | 8/10 | +1.58 / +0.941 / +0.59 | 15/20 |
| C095 (MRAA-CC) | +1.78 / +0.742 / +1.73 | 8/10 | +1.69 / +0.951 / +0.70 | 15/20 |
| C096 (control) | +1.86 / +0.756 / +1.75 | 8/10 | +1.58 / +0.941 / +0.59 | 15/20 |

Per-task terminal deltas recomputed from the canonical matrices (candidate − B0, pp):
C095 P0 `[4.0, 1.2, 3.3, 1.7, 3.8, -0.7, 5.9, 0.1, 0.5, -2.0]` (uncovered t5, t9);
C095 P3 `[2.0, 2.4, 1.2, 1.6, 5.0, -0.2, 7.2, 2.0, -1.2, 4.6, 0.8, 0.0, 8.2, -2.2, -1.4, 0.4, 2.0, 1.2, 4.0, -3.8]`
(uncovered t5, t8, t13, t14, t19). The two failure shapes are (i) **acquisition** deficits on the newest
tasks (P0 t9 diag −2.0; P3 t14 diag −4.2, t19 diag −3.8) and (ii) **relative retention** deficits of
LEBT-era tasks (P3 t8 diag +2.8 → terminal −1.2; t13 diag +3.0 → terminal −2.2).

C095/C096 telemetry (diag_counts) settles the previous round's dilution question: the *uncompensated*
MRAA analytical feature-gradient norm was `0.000248` (P0, C0=50) and `0.000460` (P3, C0=25) per batch,
i.e. it **grew** rather than decaying as `1/sqrt(C)`; the applied `sqrt(C/C0)` factor averaged 1.342
(P0) / 1.949 (P3) and raised the effective loss 1.095× / 1.517× (loss mean 0.00884→0.00964 P0,
0.04677→0.07097 P3) without changing the coverage pattern (15/20). So cardinality dilution is not the
binding mechanism and the MRAA family's fixed-weight dose is not the lever.

## 3. Two tentative questions formed before reading history (anti-anchoring)

From the task observations and the source alone (before consulting the frontier / postmortems):

- **Q1 (acquisition / equilibrium).** The only KD term whose gradient reaches the backbone is
  `L_new2old = MSE(D_g(z_new), z_old)` (`bicyc_lebt.py:_distill_routed`), weighted by the frozen
  `lambda_bi = 2.95`; on LEBT-active tasks its feature gradient is ~10× the CE feature gradient (C089
  probes: 0.08–0.12 vs 0.01). The loss is a raw-coordinate MSE: under a global rescaling of the feature
  frame `z -> alpha z` it scales as `alpha^2`, while the canonical readout (L2-normalised prototypes and
  queries) and the CE term are scale-gauge invariant. If the frame's feature scale grows along the chain,
  the *effective* stability/plasticity ratio drifts with an arbitrary gauge.
- **Q2 (retention / state).** The stored covariance trace dilates ~1.09–1.15× per LEBT hop; every
  statistic that mixes pre- and post-transport frames (e.g. the APG separability ratio `sbn/(sbn+sw)`)
  is then mis-scaled. (This became the seed of the *other* candidate C098 in this round; C097 keeps Q1.)

## 4. Hypothesis (C097)

**H-C097.** The frozen `lambda_bi` dose of the new→old anchor is calibrated at the feature scale of the
LEBT-onset configuration, but the anchor is a raw-coordinate MSE while the readout and the CE term are
invariant to a global rescaling of the feature frame. Every LEBT boundary transports the stored
old-class Gaussians through `A_g` and dilates the feature/covariance scale (~1.09–1.15× per hop;
measured within-class energy 160.79 at P3 t5 → 1078.25 at t19 = 6.7×, i.e. `s_t^2` growth ≈ 6.7× over
14 hops). The anchor's stiffness relative to CE therefore grows by the same factor along the chain, and
**more on P3 (15 LEBT hops) than on P0 (5 hops)** — a protocol-dependent dose drift produced by an
arbitrary gauge. This over-anchoring is a primary cause of the late-task acquisition deficit
(P0 t9, P3 t14/t19) and of the long-horizon late-task acquisition collapse.

**Mechanism.** Express the anchor in feature-scale-relative units with a run-fixed reference captured
at the first routed batch:

```
s_t^2 = mean_{i,d} z_old[i,d]^2                (frozen teacher batch, detached)
s_ref^2 = s_{t0}^2                             (first LEBT-routed batch of the run)
f_t = min(1, s_ref^2 / max(s_t^2, eps)) in [MIN_FACTOR, 1]
L_new2old' = f_t * L_new2old
```

`f_t = 1` at onset (bit-identical parent there), decreases in proportion to the accumulated
feature-power growth, never exceeds 1, and is invariant to a global frame rescaling (gauge invariance,
unit-tested). Only `L_new2old` is rescaled: it is the only KD term reaching the backbone; `L_old2new`,
the cycles and the cosine `L_pair` train the adapter / distiller only and stay untouched so the
boundary transport fit is not slowed down. No task index, protocol literal, class count or future
information enters; only `z_old` (a frozen teacher tensor of the current batch) is read.

## 5. Historical basis and mechanism-level novelty (7-field check)

Precedents checked in `mechanism_fingerprints.json` / archives:

| candidate | intervened object | difference from C097 |
|---|---|---|
| C013 (old, `use_bi_scale_norm`) | bidirectional loss scaled by **class counts / entropy** | no feature-scale gauge; different variable |
| C030 (old) | adapter regression loss normalised by paired-feature MSE | adapter loss only; not the backbone anchor |
| C095 / C096 | MRAA angular anchor multiplied by `sqrt(C/C0)` (**class count**) | different term (angular anchor), different variable (C), different path (no backbone MSE) |
| C081 (SPMA) | anchor **metric** `P_D` (mode reweighting) | mode-wise metric change, not a scalar feature-scale gauge |
| C045 | remove the `(I-P_D)` bypass gradient | structural removal, not dose normalisation |
| C055 | scale-free replacement of `loss_ac` (log-det) | different term (anti-collapse), different math |
| C039 / C033 | trace-normalised QMC pushforward of `C_slow` | state recursion, not the training anchor |
| C074 / C082/C085 / C076 | readout / covariance-gauge state fixes | readout/state, not the training anchor dose |

No prior candidate normalised the new→old anchor by the frozen teacher's feature power (or by any
feature-scale gauge). The closest conceptual neighbour is the dormant `GLIA_LOSSNORM=c13` switch in
`bicyc_lebt.distill_bidirectional`, which divides the whole KD block by the **student's** batch second
moment; that is gameable (shrinking the student features lowers the loss) and was never dispatched in
the H6-AR lineage. C097 instead uses the **frozen teacher's** power (`z_old`, no gradient) and a
run-fixed reference, so the factor cannot be gamed by the student and is exactly 1 at onset.

## 6. Mathematical derivation

Let `z` denote features in the current frame. **Gauge symmetry of the objective.** The canonical readout
scores `d_c(u) = (u - m_c)^T P_c (u - m_c)` with `u = z/||z||`, `m_c = mu_c/||mu_c||`; for every
`alpha > 0`, `(z, mu) -> (alpha z, alpha mu)` leaves `u`, `m_c` and `P_c = inv(norm_cov(Sigma_c + 3 d I))`
unchanged (`norm_cov` divides by the diagonal std, so `P_c` is invariant to `Sigma_c -> alpha^2 Sigma_c`).
CE is invariant under `(z, W) -> (alpha z, W/alpha)`. The anchor `L(z) = mean ||D_g(z) - z_old||^2`
satisfies `L(alpha z) = alpha^2 L(z)`. Write the feature frame as `z = alpha * z_hat` with `alpha_t`
the accumulated scale; then

```
g_anchor(z) = dL/dz ~ 2 (D_g(z) - z_old) / S        ~ O(alpha)
g_CE(z)     = W^T (p - y)                            ~ O(1/alpha)   (W adapts so W z = O(1))
=>  ||g_anchor|| / ||g_CE||  ~  alpha^2  ~  s_t^2 / s_ref^2 .
```

The frozen `lambda_bi` was calibrated at `s_ref^2` (LEBT onset); at task t the relative dose is
`lambda_bi * (s_t^2 / s_ref^2)`. Measured drift: 6.7× on P3 (t5→t19), ~1.7× on P0 (t5→t9) at 10ep, and
larger at longer budgets (C019 archive: raw within-class trace 273.6→605.2 P0 and 325.8→1984.6 P3 at
30ep). Normalising by `f_t = s_ref^2 / s_t^2` gives

```
L'(alpha z) = alpha^2 L(alpha z) * (s_ref^2 / (alpha^2 s_t^2)) = L(z) * s_ref^2 / s_t^2
```

i.e. `L'` is exactly gauge-invariant, so the anchor-to-CE gradient ratio is restored to its onset value
at every hop and both protocols. Properties: `f_t <= 1` (never stronger than the frozen dose);
`f_t = 1` iff `s_t^2 <= s_ref^2`; monotone non-increasing in `s_t^2`; `f_t >= MIN_FACTOR = 0.05`
(numerical guard only — observed range at 10ep ≈ [0.15, 1.0]); fail-open (`f=1`) on degenerate input.

**Equilibrium argument.** With the anchor spring stiffness `k ~ 2 lambda_bi f_t (1-M_D)^2 / S` and the CE
drive `g_CE`, the equilibrium feature displacement scales as `g_CE / k`. Because `g_CE ~ 1/alpha` and
`k ~ alpha` (parent) vs `k ~ 1/alpha` (C097), the parent's equilibrium displacement shrinks as
`1/alpha^2` along the chain while C097 keeps it at the onset value — the predicted recovery of late-task
acquisition, largest on P3 where `alpha^2` grows most.

## 7. Code mapping

- **new** `src/approach/h6_c097_sgna.py`: `ENV_FLAG="GLIA_H6_SGNA"`, `MIN_FACTOR=0.05`,
  `flag_enabled(cfg)`, `feature_power(z_old)`, `class AnchorScaleGauge` (`observe`, `growth_max`,
  `stats`).
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_scale_gauge_normalized_anchor` appended
  last (default `False`).
- `src/approach/glia61/config.py`: `use_scale_gauge_normalized_anchor=True` on the `H6-AR` entry only.
- `src/approach/bicyc_lebt_apg.py`: construct `self._sgna = AnchorScaleGauge()` iff the flag is enabled;
  `post_train_process` emits one `h6_c097_sgna` record per task via `_apg_emit` (max-aggregated into
  `diag_counts`).
- `src/approach/bicyc_lebt.py` (`_distill_routed`): after `L_new2old` is formed in all three branches,
  `_sgna = getattr(self, "_sgna", None); if _sgna is not None: L_new2old = L_new2old * _sgna.observe(z_old)`.
  `L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair`, `loss_ac`, masks, transport write and readout are
  untouched.
- **tests** `tests/test_h6_c097_sgna.py` (7 tests).

## 8. Invariants

1. Flag off (legacy or any non-H6-AR variant): `self._sgna is None`, parent arithmetic bit-identical.
2. At the first routed batch `f=1` exactly (parent dose at onset).
3. `f_t <= 1` always; `f_t >= MIN_FACTOR`; fail-open `1.0` on degenerate/NaN/zero input without state change.
4. Gauge invariance: `L_new2old * f_t` is invariant under `z_old, z_new, D_g(z_new) -> alpha * (...)` (test V4).
5. `FROZEN_H6_EFF` config hash unchanged (`2d93f81d…b287`, test V6).
6. Only `L_new2old` is rescaled; adapter/cycle/pair losses untouched (test V6).
7. Telemetry keys are numeric floats on every task (pre-onset tasks emit zeros), so `diag_counts`
   max-aggregation always contains the declared effect counters.

## 9. Verification contract (CPU only, no GPU training)

- Local AST + import of `approach.bicyc_lebt_apg`; local unit tests `test_h6_c097_sgna` (7/7).
- Server CPU (fresh exact-named directory per candidate, base `git archive` + payload SHA256 0 mismatch):
  new tests + related regression modules; stdout/stderr/rc saved; directory removed afterwards.
- No formal training, no GPU, no push.

## 10. Falsification conditions

1. **Inert**: `c097_sgna_growth_max <= 1.0001` on both protocols (the teacher feature power does not
   grow along the chain) → the factor stays 1 and the hypothesis is untested by the run.
2. **Active but non-binding**: `c097_sgna_growth_max > 1.05` and `c097_sgna_weaken_max > 0.05` on both
   protocols, yet any of the six 10ep seed0 signed deltas `<= 0` or terminal coverage `< 8/10` (P0) /
   `< 16/20` (P3).
3. **Wrong direction**: the factor is active at late tasks but the acquisition cells (P0 t9, P3
   t14/t19 diagonals) do not improve, or `F_last` degrades by more than the parent margin (retention
   collapse like C045/C047).
4. **Harmful**: consistent thin-cell regression vs the C074 parent profile.

## 11. Experimental plan (Controller-owned)

- 10ep seed0, P0 and P3, `v3_strict` (six signed deltas > 0 and coverage ≥ 8/10, ≥ 16/20) vs matched
  B0-H6WEIGHT. Read `c097_sgna_growth_max`, `c097_sgna_factor_min`, `c097_sgna_weaken_max`,
  `c097_sgna_ref2` first; then per-task terminal deltas (t9 P0; t14/t19 P3 acquisition, t8/t13
  retention). Pass → 30ep seed0 → 200ep seeds [0,1]. Any gate failure stops the candidate (no in-place
  tuning of `MIN_FACTOR`).
- Diagnostics: compare the anchor's relative gradient at late tasks (telemetry `growth_max` × λ_bi) and
  check that early-task (t0–t4, pre-onset) metrics are bit-identical to the parent (the mechanism does
  not touch the pre-onset path).

## 12. Risks / limitations

- Weakening the anchor at late tasks could cost retention (the C045/C047 direction); the gauge argument
  says the parent was *over*-dosed relative to onset, not that the anchor is unnecessary. Falsifier 3
  covers this.
- If the feature scale is bounded by weight decay rather than by transport dilation, `growth_max ≈ 1`
  and the mechanism is inert (falsifier 1).
- The factor uses a per-batch teacher power (16k numbers) so it is low-variance, but a single
  pathological batch is floored at `MIN_FACTOR`.
