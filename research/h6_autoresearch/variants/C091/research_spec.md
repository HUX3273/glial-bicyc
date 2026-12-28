# C091 — FSOR: Full-Support Slow-Ca Overlap Reference for the D-Router Core/Bridge Gate

- **candidate_id**: `C091` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `eb04bccd237c33d4325f4ee81015fb6b0e891713` (parent lineage C074 `3e2b5361`; harness sync only)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: candidate (autonomous round; no manual_research binding on this task)

---

## 1. Scientific question and hypothesis

### 1.1 The measured bottleneck (own diagnostic, raw evidence)

C074 (TTFC) passes 10ep exactly at the gate threshold: P0 coverage 8/10
(misses t5 −0.4, t9 −1.7), P3 16/20 (misses t8 −0.8, t13 −2.6, t14 −1.0,
t19 −3.0).  The same thin cells recur in C083–C090.

A decomposition of the C074 10ep matrices against B0-H6WEIGHT into
**task-aware** (`acc_taw`, argmin restricted to the current task's classes)
and **task-agnostic** (`acc_tag`, argmin over all seen classes) accuracy
(`_c074_10ep_taw.txt`, fetched read-only from the server runs
`R351_B0_s0` and `ar_runs/3e2b536147e6/10ep`) gives a sharp result:

- C074 `taw` terminal deltas vs B0 are **non-negative on almost every cell**
  (P3: t8 +13.6, t19 +12.0, t5 +7.8, t3 +5.6, t7 +5.2, t9 +4.6, t10 +4.8,
  t11 +9.0, t12 +3.0, t14 +2.6, t15 +2.4, t16 +2.6, t17 +2.0, t18 +2.2,
  t1 +3.0, t2 +1.2, t4 +1.6; only t0 −0.6, t13 0.0; P0: all ≥ 0 except none,
  t9 0.0, t5 +0.8, t4 +5.5, t2 +3.8);
- C074 `tag` terminal deltas are negative exactly on the thin cells.
- Therefore the thin-cell deficit is **cross-task absorption**:
  `taw − tag` (own new class nearest among the current task's classes, yet a
  stored OLD-class prototype closer in the full argmin) exceeds B0 by
  **+15.0pp on P3 t19, +14.4pp on P3 t8, +9.6pp at P3 t14 birth, +4.4pp on
  P0 t8 birth** (terminal diff P0 t9 +1.7pp).  The candidate's within-task
  separation is fine; old-class prototypes are systematically over-competitive
  for new-task queries.

### 1.2 Source fact: the D-router core/bridge gate is saturated to "bridge"

`LEBTController.build()` (lebt_controller.py:1002–1019) classifies each
old-space mode:

```
core   = ca_old * (1 - ov_old)       # consolidated old memory, NOT reused by new task
bridge = ca_old * ov_old             # consolidated old memory, REUSED by new task
M_D    = floor_D + (1 - floor_D) * core + bridge_D * bridge      # floor_D=0.15, bridge_D=0.55
P_D    = (U_old * M_D) @ U_old.T ;  D_g(x) = x + (D(x) - x) P_D
```

`ov_old = _overlap(e_cur_old, e_old, width=1.0)` compares the incoming task's
energy share `e_cur_old` (normalised variance of current-task features along
`U_old`, sum = 1) with the **old memory's energy share** `e_old` (per the
`_overlap` docstring: "the old memory's share (slow-Ca energy)").

With the discriminative-basis router wired in (C002/C003 lineage, still the
active H6-AR path), `e_old` returned by
`DiscriminativeSpectralRouter.build_full_discriminative_basis`
(h6_invariant_ops.py:745–763) is the **soft-mask truncated** profile:

```
energy = zeros(S); energy[:k_eff] = w; energy = energy / energy.sum()
k_eff = clip(round(PR), min_rank=2, max_rank=12)
```

so `e_old == 0` on at least `S - 12 = 52` of the 64 modes.  `_overlap`
clamps both arguments at `1e-12`:

```
ov_old_j = sigmoid((log(max(e_cur_j,1e-12)) - log(max(e_old_j,1e-12))) / width)
```

For every mode outside the top-`k_eff` support: `log(e_old_j) = log(1e-12) =
-27.63`, while `e_cur_j` is a variance share in `[1e-3, 1e-1]` (log in
[−6.9, −2.3]) → sigmoid argument ≥ 20 → **`ov_old_j = 1` to machine
precision** (sigmoid(20) = 1 − 2e−9).  Hence on ≥52/64 modes:

```
core   = ca_old * (1 - 1) = 0
bridge = ca_old * 1      = ca_old
M_D    = 0.15 + 0.55 * ca_old          (instead of the core value 0.15 + 0.85 * ca_old)
```

Because `bridge_D = 0.55 < 1 - floor_D = 0.85`, the learned-distiller weight
`M_D` is systematically lowered by `0.30 * ca_old` on the bulk modes, and the
identity-bypass pin `1 - M_D` (raw coordinate pin `D_g ≈ 0.85x + 0.15D` on
plastic modes) is correspondingly **stronger than the mask semantics
intend**.  The A-side already uses the full-support slow-Ca share:
`ov_new = _overlap(e_cur_new, v_new / v_new.sum())` with
`v_new = diag(U_new^T C_slow U_new)`; in the pre-router legacy path `e_old`
was `lam / lam.sum()` of the old mean covariance (also full support).  The
discriminative-basis wiring silently changed the support of the D-side
reference.

**Hypothesis (FSOR).**  The D-router core/bridge distinction must be
evaluated against the old memory's full-support slow-Ca energy share
`v_old / v_old.sum()` in the same `U_old` basis (the same reference the A-side
`ov_new` uses).  Restoring it raises `M_D` by `0.30 * ca_old` on the modes
where `ov_old` was saturated, moves weight from the raw identity pin to the
learned distiller `D`, and therefore relieves the coordinate pin that holds
new-task features inside the old-frame region where old prototypes win the
cross-task competition (the measured `taw − tag` absorption).  Expected
effect: thin-cell terminal margins (P0 t9/t5, P3 t8/t13/t14/t19) improve or
hold while six signed deltas stay positive.

### 1.3 Why this is not a re-run of a falsified design

- C049 (FMRP) replaced `ca_old` and the `ov_old` reference by **Fisher
  Rayleigh quotients** `r_j = u_j^T S_b u_j / (u_j^T A u_j)` and `g_norm_j`;
  failed P0 7/10, P3 13/20.  FSOR keeps `ca_old`, `v_old`, `C_slow`, the
  basis and `M_A`/`P_A`/`W_cyc` untouched; it changes only the **support** of
  the overlap reference so the documented full-support semantics is restored.
- C010 (overlap-aware A-map mask) added an overlap penalty on the **A-side**
  `M_A`; FSOR touches the **D-side** `ov_old` reference only.
- C061 (RRB) set `U_new := U_old`; C062 (ACB) angular `S_b`; C083 (DSR)
  released the `P_D` bypass on the online current-task subspace; C081 (SPMA)
  re-metriced `L_new2old` by `P_D`; C045/C047/C050 edited the anchor gradient.
  None of them changed the `ov_old` reference or restored the core/bridge
  split on the bulk modes; FSOR leaves the anchor formula, the `P_D` formula
  and the losses untouched — it changes the input statistic that decides
  which modes are core vs bridge.

### 1.4 Cross-protocol argument

The change is a pure function of stored state (`e_cur_old`, `e_old`, `v_old`,
`ca_old`) with no task index, class count, protocol literal or scalar; the
same law applies on P0 (10 tasks × 10 classes, 9 boundaries) and P3 (20 × 5,
19 boundaries).  On both protocols the truncated `e_old` has the same
zero-support collapse (k_eff ≤ 12 < 64).

---

## 2. Historical evidence basis

- C074 parent 10ep seed0 (STAGE_PASSED): P0 `+1.990/+0.767/+1.740` cov 8/10;
  P3 `+1.780/+0.924/+0.680` cov 16/20; 30ep FAILED P0 cov 7/10 (t3 −0.7,
  t5 −1.0, t6 −0.3), P3 14/20; 200ep FAILED (P3 second-half diag collapse
  −10..−22 on LEBT-active tasks).
- C083–C090 (DSR/FDT/GBLS/drift-refresh/AR-APG/AQW/RGC-APG/SPTR): all six
  signed deltas positive, all failed 10ep coverage on the same thin cells
  (P0 7–8/10, P3 13–15/20).  C085/C082 (GBLS) passed 10ep (8/10, 16/20) and
  failed 30ep identically to the parent.
- Own taw/tag decomposition (this round, raw matrices): see §1.1.
- Source facts (base `eb04bccd`, identical `src/approach` to C074 `3e2b5361`):
  `lebt_controller.py:995` `ov_old = self._overlap(e_cur_old, e_old, ...)`;
  `:996` `ov_new = self._overlap(e_cur_new, v_new / v_new.sum(), ...)`;
  `:1004` `core = ca_old * (1.0 - ov_old); bridge = ca_old * ov_old`;
  `:1017` `M_D = floor_D + (1 - floor_D) * core + bridge_D * bridge`;
  `h6_invariant_ops.py:745-763` truncated `energy` profile (`k_eff ≤ 12`).
- `stage_config.json` / `task.gates` (read-only): v3_strict 10ep seed0 P0
  ≥8/10, P3 ≥16/20, six signed deltas > 0; 30ep same seed0; 200ep seeds [0,1].
- Mechanism evidence contract: harness `diag_counts` keys are only
  `{pgq, pgq_eval, lebt, apg}`; FSOR emits `h6_c091_fsor` records through
  `_apg_emit` (apg JSONL), so `activation_counts = ["apg"]`,
  `effect_counters = {}`.

---

## 3. Mathematical derivation

Notation: `S=64`; `U_old ∈ R^{S×S}` orthonormal old-space basis; `C_slow` =
EMA of the trace-normalised mean old-class covariance; `v_old_j = u_j^T C_slow
u_j ≥ 0`; `e_old_j ∈ [0,1]` soft-mask energy (zero outside top `k_eff ≤ 12`);
`e_cur_old_j` current-task variance share along `u_j` (sums to 1);
`ca_old_j = sigmoid((log v_old_j − log thr)/ca_width)` consolidation;
`w = ov_width = 1.0`; `f = floor_D = 0.15`; `b = bridge_D = 0.55`.

Parent:
```
ov_old_j = sigmoid( (log max(e_cur_j,1e-12) - log max(e_old_j,1e-12)) / w )
core_j   = ca_j (1 - ov_old_j),   bridge_j = ca_j ov_old_j
M_D_j    = f + (1-f) core_j + b bridge_j
```

FSOR:
```
r_j      = v_old_j / sum_l v_old_l                       (full-support slow-Ca share)
ov'_j    = sigmoid( (log max(e_cur_j,1e-12) - log max(r_j,1e-12)) / w )
core'_j  = ca_j (1 - ov'_j),   bridge'_j = ca_j ov'_j
M_D'_j   = f + (1-f) core'_j + b bridge'_j
```

Delta identity (exact):
```
M_D'_j - M_D_j = (1 - f - b) * ca_j * (ov_old_j - ov'_j)
               = 0.30 * ca_j * (ov_old_j - ov'_j)
```
On the ≥52 modes with `e_old_j = 0`: `ov_old_j = 1`; hence
`M_D'_j - M_D_j = 0.30 * ca_j * (1 - ov'_j) ≥ 0`, strictly positive unless
`ov'_j = 1`.  So `P_D' ⪰ P_D` (Loewner) in the `U_old` eigenbasis, i.e.
`D_g` moves monotonically from the identity pin toward the learned distiller
`D` on the saturated bulk modes.  On the ≤`k_eff` discriminative modes
`e_old_j > 0` and the change is only where `r_j ≠ e_old_j` (both full
support).  Properties:
- `M_D ∈ [f, 1]` always (convex combination of f, 1, b ≤ 1);
- flag off → `ov_old` identical to parent bit-for-bit;
- no new parameter, no task index / class count / protocol literal;
- if `ca_j = 0` (plastic mode) the delta is 0: the change acts only on
  consolidated old-memory modes;
- if the model's `e_cur` and `v_old` are identical on all modes the delta is
  zero (degenerate no-op).

Expected path: higher `M_D` on non-reused consolidated bulk modes →
`D_g(x) = x + (D(x)−x)P_D` weights `D(x)` more, so the anchor `L_new2old`
ceases to pin new-task features onto the previous frame there → new-class
features can separate from the stored old prototypes → cross-task absorption
`taw − tag` shrinks on the thin cells → terminal coverage up without losing
the aggregate signed deltas.

---

## 4. Code mapping (variant worktree `candidate_C091_01_f05d43fc_g1`)

| File | Change |
|---|---|
| `src/approach/h6_c091_fsor.py` (new) | `flag_enabled`, `full_support_reference`, `overlap`, `saturated_fraction`, `d_router_stats`, `fsor_telemetry` (pure CPU helpers) |
| `src/approach/h6_invariant_ops.py` | appended-last dataclass field `use_full_support_overlap_ref: bool = False` |
| `src/approach/glia61/config.py` | `use_full_support_overlap_ref=True` on the `H6-AR` entry only |
| `src/approach/lebt_controller.py` | `build()`: when flag on, `ov_old` computed against `v_old / v_old.sum()` and `self._c091_fsor_stats` filled; flag off unchanged |
| `src/approach/bicyc_lebt_apg.py` | `pre_train_process`: after `super()`, emit `h6_c091_fsor` record via `_apg_emit` when stats exist |
| `tests/test_h6_c091_fsor.py` (new) | Verification Contract V1–V7 |

Untouched: `M_A`, `P_A`, `W_cyc`, `W_cyc_new`, `ca_old`, `ca_new`, `C_slow`,
`U_old`, `U_new`, `D_g` formula, `L_new2old`, losses, APG operator, transport
write, readout, `covs_inverted`, all frozen hyper-parameters
(`FROZEN_H6_EFF` hash unchanged).

---

## 5. Invariants

1. Flag off (any variant other than H6-AR, or `GLIA_H6_C091=0`) → `ov_old`
   computed exactly as the parent (bit-identical arithmetic).
2. `M_D ∈ [floor_D, 1]` elementwise; `P_D` symmetric PSD.
3. No task index, class count, protocol literal, future state or test label
   enters; only stored sufficient statistics and current-task features
   already used by the parent build.
4. `ca_old == 0` modes unchanged; no change to the A-side or losses.
5. Telemetry `h6_c091_fsor` carries `c091_fsor_active=1`, saturated fraction,
   ov before/after means, changed fraction, core/bridge masses and `M_D`
   deltas; inert variants emit nothing.

---

## 6. Verification Contract

- **V1** flag exists only on the H6-AR `H6InvariantConfig` entry; dataclass
  default False; env kill switch `GLIA_H6_C091=0`.
- **V2** saturation proof: with a truncated `e_old` (support top-k) `ov_old`
  saturates to 1 on zero-support modes (within 1e-6) while the full-support
  reference gives non-saturated overlap.
- **V3** `full_support_reference` normalised, zero-safe, non-negative.
- **V4** `d_router_stats` exact: `M_D` recomputation and the delta identity
  `md_delta_mean = (1−f−b)·mean(ca·(ov_before−ov_after))`.
- **V5** `overlap()` matches `LEBTController._overlap` bit-for-bit.
- **V6** flag-off path equals the parent reference formula.
- **V7** source wiring (lebt_controller gate, config H6-AR flag, telemetry).
- Server CPU: fresh exact-named dir, payload SHA256 check, AST, new test
  suite, related regression modules.

## 7. Failure / falsification conditions

- Inert: `c091_ov_changed_frac == 0` or `c091_md_delta_mean == 0` on all
  boundaries (reference identical) → hypothesis untested.
- Active but non-binding: active telemetry yet any of the six P0/P3 10ep
  signed deltas ≤ 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3).
- Wrong direction: thin-cell absorption not reduced and coverage falls below
  the C074 parent profile.
- Harmful: aggregate metrics collapse vs parent with active telemetry.

## 8. Experiment plan (Controller-owned)

- 10ep seed0 P0/P3 screen (v3_strict: six deltas > 0; coverage ≥8/10,
  ≥16/20); if passed, 30ep seed0 confirmation; then 200ep seeds [0,1].
- Observe first: `h6_c091_fsor` records (`c091_ov_ref_saturated_frac`,
  `c091_ov_before_mean/after`, `c091_md_delta_mean`, `c091_core_mass_*`),
  per-task terminal deltas on P0 t5/t9 and P3 t8/t13/t14/t19, six signed
  deltas.  No Worker GPU training.

## 9. Startup Read Manifest

| Path | Ref / snapshot | Use | Complete |
|---|---|---|---|
| `autoresearch-lifecycle/memory_snapshots/ms_b5429e9ed8e6dd2e/H6_CURRENT_ARCHITECTURE.md` | snapshot ms_b5429e9ed8e6dd2e | constraint/source nav | yes |
| `.../RESEARCH_KNOWLEDGE.md`, `mechanism_fingerprints.json`, `candidate_history.json`, `knowledge_archive/C076.md` | same snapshot | historical hypotheses | yes |
| `.../directions/INDEX.md`, `LONG_HORIZON_BRIEF.md` | same snapshot | direction clue (non-binding) | yes |
| `tools/autoresearch/stage_config.json`, `src/official_metrics.py` | worktree base `eb04bccd` | contract | yes |
| `src/approach/bicyc.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`, `lebt_controller.py`, `h6_invariant_ops.py`, `glia61/config.py`, `apg_geometry.py`, `pgq_state.py`, `h6_affine_support.py`, `h6_margin.py` | base `eb04bccd` | source facts | yes (relevant sections) |
| `evidence/C074/{10ep,30ep,200ep}`, `C083..C090/10ep` metrics/matrices | local lifecycle evidence | raw observations | yes |
| server `ar_runs/3e2b536147e6/10ep/*/acc_taw-*.txt`, `runs/R351_B0_s0/*/acc_taw-*.txt` | read-only SSH fetch | raw taw/tag diagnostic | yes |
| `task` JSON fields (gates, output_schema, parent, variant_worktrees) | claim result `_claim_C091_01.json` | contract | yes |
| `task.manual_research` | — | none present this round | n/a |

Missing/not read: `direction_brief_path` B_ANCHOR body (only INDEX read;
non-binding clue); no 30ep/200ep C074 raw `acc_taw` pulled.
