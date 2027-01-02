# C145 AGO — Mastery-gated opening of the boundary adapter gate P_A

Variant A (worktree `variant_worktrees[0]`, candidate `C145`) of task
`evolve_C145_01_d135051f`.  Parent chain: base `391d29f6c` (= C120 `98630fa47`
+ harness `24678f06be47`); the documented development-parent stack C122 AVP +
C131 MGO is ported verbatim from `ar/C131-10ep` before the new mechanism is
added (see §6).

## 1. Problem and hypothesis

### 1.1 Observed failure (raw task evidence)

* Failed reference C144 (BTCD, sha 3bd0838a4602): 200ep final acceptance
  `ALGORITHM_GATE_FAILED` on **coverage only**.  All six 2-seed mean signed
  deltas are positive (P0 d_A_inc +1.0773, d_A_last +1.3450, d_F_last +0.9250;
  P3 +1.0399 / +1.5200 / +6.8400) while terminal coverage is P0 [6,7]/10 and
  P3 [12,12]/20 (gate needs 8/10 and 16/20 on every seed).
* Sibling C143 (CRB, sha 6f2ef976f) failed the 30ep seed-0 confirmation gate:
  P0 +1.8809/+2.0900/**-4.6700**, P3 +2.1132/+2.2200/**-7.7100**, coverage P0
  8/10, P3 11/20.  Its newborn radial covariance parity lifted acquisition but
  destroyed retention: the readout class constant is zero-sum.
* The same per-task shape recurs in every 200ep member of the lineage
  (recomputed this round from the evidence matrices): terminal deltas are
  strongly positive on early tasks (C144 P3 s0 t0..t9 = +13.3..+15.8 at best)
  and negative on the last tasks (t11 -2.0, t13 -4.8, t15 -2.4, t16 -9.2,
  t17 -14.8, t18 -6.4, t19 -21.6); the newborn diagonal delta falls with LEBT
  hop count (-0.8 at t5 to -20.6 at t19 for C131 P3 s0).
* New per-task recomputation this round (evidence matrices of C131/C144):
  a newborn class **recovers +5..+11 pp one boundary after birth** in P3
  (C144 s0: t14 diag 43.4 -> 51.4 at t15 -> 53.2 at t16; t18 40.0 -> 49.6;
  s1: t15 43.2 -> 54.2) while B0 **decays** (-1.8..-9.0 over the same hops).
  In P0 the candidate instead decays slightly less than B0.  The terminal
  accuracy of a late task is therefore its birth accuracy plus this
  post-birth recovery, and coverage on P3 t11..t18 is decided by the
  *recovery* channel (t19 has no next boundary).
* Offline probe of the archived C074 200ep P3 seed-0 t19 state
  (`_diag_C074/diag_full_post_state.pt`, 95 aged + 5 newborn classes, 250
  newborn validation features) this round: deployed accuracy 0.488; own
  cosine 0.483 vs max-old cosine 0.471; aged readout constant s_c median
  0.864 vs newborn 1.008/1.065/0.995/0.958/0.974; aged radial/tangential
  covariance ratio 2.06 vs newborn 1.23/0.87/1.42/1.64/1.40.  The recovery
  tracks the s_c discount a class acquires at its **first transport** (s_c
  1.0 -> 0.86, radial ratio 1.3 -> 2.1 by 3 hops, flat thereafter) — i.e. it
  is produced by the boundary transport write, not by the readout alone.
* Source facts (base `391d29f6c`, confirmed by reading the code):
  - `bicyc_lebt.Appr._adapt_routed` builds `A_g = ctl.wrap(adapter, "A")` and
    uses the *same* object both in the refit loop and in the QMC transport
    write (`_pgq.map_class(c, old_means[c], old_covs[c], A_g, ...)`).
  - `LEBTSpectralTransport.forward(x) = x + (net(x) - x) @ P`, with
    `P_A = U_new diag(M_A) U_new^T`, `M_A = floor_A + (1 - floor_A) * ca_new`,
    `floor_A = 0.15` (`GLIA_LEBT_FLOOR_A`), `ca_new = consolidation(diag(U_new^T
    C_slow U_new)/sum)` with `tau = 0.5`, `ca_width = 0.7`.
  - `C_slow` is the EMA of the trace-normalised mean stored within-class
    covariance; as the stored covariances whiten over hops its profile
    flattens, so `ca_new` approaches a uniform profile and
    `M_A -> 0.15 + 0.85 * ca_uniform` (measured `M_A_mean = 0.605`,
    `P_A_trace = 38.7/64` at P3 t19 in the C074 LEBT diag; `0.625`/`40.0` at
    t5).  At late hops the A-gate is therefore close to a **uniform** damping
    `P_A ~ 0.60 I` of the adapter's residual.
  - C131 MGO (already in the development-parent stack) opens the *distiller*
    gate `P_D^(m) = (1-m)P_D + mI` after CE mastery.  With the backbone
    anchor pin removed, the per-boundary frame drift the backbone produces
    must be absorbed by the boundary map `A_g`, whose gate is still closed.

### 1.2 Core hypothesis (falsifiable)

**The residual 200ep late-hop newborn acquisition deficit of the C122/C131
lineage is carried by the boundary adapter gate `P_A`.**  After MGO frees the
backbone, the boundary refit has to represent the largest frame motion of the
sequence; `P_A ~ 0.60 I` damps the adapter residual uniformly by ~40 %, so the
deployed transport map lags, the transported old-class Gaussians are
misplaced, and the post-birth recovery of the late newborn classes (measured
+5..+11 pp, the coverage-relevant channel) is capped.  Opening the gate
itself after CE mastery,

    P_A^(m) = (1 - m) P_A + m I ,    m(D) = clamp((D - D0)/W, 0, 1)^2

with `D` the task's mastery-integrated CE epochs (the base MGO observable,
`D0 = 10`, `W = 20`), turns `A_g` into the official free-MLP boundary adapter
at `m = 1` and is an exact no-op while `D <= 10` (a 10-epoch task accumulates
at most ~9 mastery-epochs).

### 1.3 Relation to the closest historical mechanisms (dedup)

| prior | object | difference |
| --- | --- | --- |
| C131 MGO | distiller gate `P_D` during within-task training | AGO changes the **boundary adapter gate** `P_A` (refit objective + QMC transport write); different map, different stage, different target (transport accuracy / state quality, not the backbone anchor Jacobian). |
| C129 MGBR / C045 / C083 | bypass Jacobian `(I-P_D)` release | same object as C131, not `P_A`. |
| C121 / C122 AVP | solve the *routed* refit objective (exact last-layer solves that already contain `P_A^{-1}`) | AVP keeps `P_A` and compensates inside the linear solve; AGO removes `P_A` itself from the deployed map. |
| C105 BRAS | rebuild `U_new` / `P_A` from post-training activity | C105 keeps the floor 0.15 and the consolidation mask; AGO leaves the basis untouched and lifts the gate to identity after mastery. |
| C123 OCT / C125 / C130 / C133 / C135 | state-side transport corrections on the *output* of the map | AGO acts on the map's spectral mask (its capacity), not on the write statistics. |
| C144 BTCD | refit-objective penalty on old/new alignment | BTCD adds a hinge; its measured `btcd_gain` was **negative** (-0.0046, hinge mean 2.8e-4), i.e. the mechanism was essentially inactive. |

Verdict: not a re-submission of a failed mechanism; the intervened object
(`P_A` in the deployed boundary map) has not been modified by any prior
candidate.

## 2. Mathematical derivation

Notation: `S = 64` feature dimension; `U_new` orthonormal new-space basis
(`S x S`); `M_A in [0.15, 1]^S` the per-mode mask; `A` the 64-2048-64 GELU
adapter (parameters `theta`); `x` an old-frame feature.

Parent map and gated map:

    P_A       = U_new diag(M_A) U_new^T
    A_g(x)    = x + (A(x) - x) P_A
    P_A^(m)   = (1 - m) P_A + m I
    A_g^(m)(x)= x + (A(x) - x) P_A^(m) = (1 - m) A_g(x) + m A(x)

Mastery observable (identical to C131 MGO, tracked by `h6_c131_mgo.update`):

    l_ref = mean CE of the task's first epoch (frozen after B batches)
    l_ema <- 0.95 l_ema + 0.05 l_b
    mu_b  = clamp(1 - l_ema / l_ref, 0, 1)
    D     = (1/B) sum_b mu_b              (mastery-integrated epochs)
    m(D)  = clamp((D - 10)/20, 0, 1)^2

Properties:

1. **Exact no-op at m = 0.** `A_g^(0) = A_g`; `open_adapter_map` returns
   `ctl.wrap(adapter, "A")` (the parent cached wrapper) for `m <= 1e-12`, so
   every 10-epoch task (`D <= 9 < 10`, hence `m = 0` on every batch) is
   bit-identical to the development parent.
2. **Monotone capacity.** `tr(P_A^(m)) - tr(P_A) = m (S - tr(P_A)) = m *
   bypass_dim >= 0`; the residual damping `I - P_A^(m) = (1-m)(I - P_A)`
   vanishes at `m = 1`.
3. **Gradient to the adapter** (during the refit, `A` is trained through the
   opened map):
   `dL/dtheta = J_A(x)^T [dL/dA_g^(m)] P_A^(m)`.  At `m = 1` this is the
   official free-MLP chain rule `J_A^T dL/dA_g`.
4. **Transport write.** The transported class Gaussian is
   `mu_c' = mean_k A_g^(m)(X_{c,k})`, `Sigma_c' = Cov_k(A_g^(m)(X_{c,k}))`
   with `X_{c,k}` the QMC cloud of the stored Gaussian; at `m = 1` this is the
   B0 transport map.
5. **Dose monotonicity.** `D` is non-decreasing over a task, so `m` is
   monotone in the post-saturation training time and saturates at 1; longer
   budgets cannot make the gate more restrictive.
6. **No task index, no task count, no protocol literal, no future
   information**: `D` is computed from the task's own CE trajectory.

## 3. Mechanism path (single object)

1. During the task, `h6_c131_mgo.update` (already in the stack) accumulates `D`.
2. At the boundary (`_adapt_routed`), before the refit, `A_g` is built as
   `open_adapter_map(ctl, adapter, m)` with `m = current_mastery(self)`.
3. The refit loop, the support anchor, and the QMC transport write all use
   this single object.
4. Telemetry `h6_c145_ago` is emitted per boundary through `self._apg_emit`.

Everything else (CE, AC, APG routing, anchor loss, `L_old2new`, cycles, `P_D`,
MGO, AVP, TTFC readout, stored statistics) is untouched.

## 4. Code mapping

| file | change |
| --- | --- |
| `src/approach/h6_c145_ago.py` (new) | `flag_enabled`, `open_fraction`, `current_mastery`, `bypass_dimension`, `gate_trace_delta`, `GateOpenedAdapter`, `open_adapter_map`, `telemetry_record` |
| `src/approach/bicyc_lebt.py` | import; `_adapt_routed`: build `A_g` through `h6_c145_ago.open_adapter_map` when the flag is on and `m > 0`, emit telemetry |
| `src/approach/h6_invariant_ops.py` | `use_c145_boundary_adapter_gate_opening: bool = False` (appended last) |
| `src/approach/glia61/config.py` | flag set `True` on the `H6-AR` entry only |
| `tests/test_h6_c145_ago.py` (new) | T1–T7 |

Ported development-parent stack (verbatim from `ar/C131-10ep`, unchanged):
`src/approach/h6_c122_avp.py`, `src/approach/h6_c131_mgo.py`,
`tests/test_h6_c122_avp.py`, `tests/test_h6_c131_mgo.py`, the
`bicyc_lebt.py`/`bicyc_apg.py` wiring of `use_alternating_varpro` /
`use_mastery_gated_distiller_gate`, the `H6InvariantConfig` fields and the
`H6-AR` config entries (`use_alternating_varpro=True`,
`varpro_alt_rounds=2`, `use_mastery_gated_distiller_gate=True`).

## 5. Invariants

* `m == 0` -> the exact parent object; `m == 1` -> `A_g = A`.
* `P_m = (1-m) P_A + m I` is symmetric with spectrum in `[0.15, 1]` and lies
  between `P_A` and `I` in Loewner order.
* The opened map is a pure `nn.Module` with a non-persistent buffer; it adds
  no parameters and no state.
* Telemetry is write-only (`_apg_emit`), numeric, and emitted once per
  boundary.

## 6. Why this base

The worktree base is `391d29f6c` (C120 + harness), the task's
`worktree_base_sha`.  The C131 stack (C122 AVP + C131 MGO) is ported verbatim
because it is the strongest 200ep configuration of the C074/C120 lineage
(C131 200ep: P0 +1.377/+1.890/+1.810 coverage [8,7]/10, P3
+0.796/+0.980/+6.045 coverage [13,11]/20, 10ep and 30ep STAGE_PASSED; C144
200ep with the nearly-inactive BTCD hinge scored [6,7]/[12,12]).  Porting it
unchanged isolates the new `P_A` gate as the single differential object and
keeps the 10ep/30ep screening profile that the lineage is known to pass.

## 7. Verification Contract

* **Unit (CPU):** T1 flag gating (H6-AR only, `GLIA_H6_AGO=0`); T2 ramp
  values; T3 mastery read-out from `_mgo_D`; T4 forward identity
  `x + (net(x)-x) P_m`, `m=0` parent / `m=1` bare adapter, gradients to the
  adapter; T5 map selection and trace identities; T6 telemetry fields and the
  declared guard counters; T7 source wiring.
* **Server CPU (independent dir, SHA256 verified, AST):** new tests + 19-module
  regression.
* **Formal (Controller):** 10ep seed 0, 30ep seed 0, 200ep seeds [0,1] with
  the live `task.gates` (v4 dual channel; coverage >= 8/10 P0, >= 16/20 P3).
* **Mechanism telemetry to read first:** `ago_active`, `ago_boundaries_delta`,
  `ago_m_last_delta`, `ago_opened_delta`, `ago_gate_trace_delta`,
  `ago_pa_trace_delta`, `ago_pa_bypass_dim_delta`, `ago_mastery_epochs_delta`.
  At 10ep `ago_m_last_delta == 0` and `ago_opened_delta == 0` on every cell
  (exact no-op); at 200ep `ago_m_last_delta == 1` and
  `ago_gate_trace_delta ~ S - tr(P_A) ~ 25`.

## 8. Falsification / failure conditions

1. **Inert / miswired:** `ago_active == 0` or `ago_boundaries_delta == 0` on
   any cell; or the `m == 0` path differs from the parent arithmetic.
2. **Untestable:** at 200ep `ago_m_last_delta == 0` on every LEBT-active task
   (ramp never fires).
3. **Premise false:** gate opened (`ago_m_last_delta >= 0.9`,
   `ago_gate_trace_delta ~ 25`) without a per-task newborn-diagonal /
   post-birth-recovery improvement on late P3 tasks relative to C131/C144.
4. **Harmful:** any 10ep signed delta <= 0 or 10ep coverage below 8/10 / 16/20;
   or `d_F_last <= 0` at 30ep/200ep; or P3 coverage below the C131 baseline
   ([13,11]).
5. **Overfit transport:** a freer adapter that fits the current-task pairs
   better but degrades the old-prototype transport (visible as a rise of
   `A_last`/`F_last` loss or as a later `support_install`/transport overlap
   degradation).

## 9. Experiment plan (Controller-owned)

| stage | seeds | purpose | stop rule |
| --- | --- | --- | --- |
| 10ep | 0 | screen; exact no-op of the new gate expected, parent profile must pass | fail if any delta <= 0 or coverage < 8/10 / 16/20 |
| 30ep | 0 | partial opening (`D ~ 16-18`, `m ~ 0.1`) | gate A/B as live config |
| 200ep | 0,1 | full opening (`m = 1`); the target is P3 coverage >= 16/20 per seed with all six mean deltas > 0 | Channel A only |

Mechanism diagnostics to report before aggregate metrics: the `h6_c145_ago`
counters above, the per-task terminal/diagonal profile (P3 t10..t19, P0
t7..t9), and the post-birth recovery `a[t+1,t] - a[t,t]`.
