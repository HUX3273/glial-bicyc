# H6 Multi-Mechanism Research Directions

Status: active since 2026-12-22 (2-seed policy; seeds 0 and 1 only).

The controller (`tools/autoresearch/lifecycle.py`) assigns every candidate a
primary direction from the portfolio below by **least-used rotation**
(`choose_next_direction`). The mapping from direction key to candidate is
stored in `autoresearch-lifecycle/state.json` (`candidate["direction"]`).
The purpose is to stop the autonomous search from collapsing into repeated
re-parameterisations of one mechanism family, and to make the historical
evidence on each mechanism explicit.

## Portfolio

| ID | key | mechanism family | status (2026-12-22) | first assigned |
|----|-----|------------------|---------------------|----------------|
| A | `a_map_continuity` | Boundary-local A-map dynamics / optimizer-scheduler continuity across task boundaries | not yet explored as a primary direction | next least-used (planned C005) |
| C | `transport_composition` | Composition-aware Gaussian transport and moment-closure accumulation | not yet explored | after A |
| D | `lebt_basis_geometry` | Discriminative LEBT routing-basis dynamics (C003 class-centre basis stability / rank / rotation) | C003 built the static basis; dynamics not yet controlled | after C |
| E | `apg_long_horizon` | APG long-horizon readout exposure and interaction with the A-map | only measured/ablated (R374, R358); not yet used as an active mechanism | after D |
| F | `open_direction` | New source-grounded mechanisms beyond the fixed list | open | rotates in after E |
| B | `affine_support_anchor` | Support-extrapolation-aware affine A-map anchor on Gaussian sufficient statistics | **already explored: C001-C004** (ridge-affine anchor; covariance-aware variants) | only on explicit re-assignment |

The list order for tie-breaking is A, C, D, E, F, B, so the heavily used
affine-anchor family B comes last and only returns when every other family has
received at least as many candidates.

## Direction details

### A. Boundary-local A-map dynamics / optimizer-state continuity (key `a_map_continuity`)

- Evidence: R358 forensics — 30ep A optimizer steps per boundary 255 (P0) vs
  120 (P3); boundaries 9 vs 19; total A steps ~2295/2280; transport ops 450 vs
  950; APG routed batches 2040 vs 3360. The total optimization work is nearly
  the same while the boundary segmentation differs by 2x, yet the outcomes
  differ. This points to the reset of the A-map optimizer/scheduler at every
  task boundary as a candidate cause of accumulated composition mismatch.
- Starting hypothesis: carrying A-map optimizer momentum/scheduler state
  across boundaries (or making the boundary-local update contraction-aware in
  the sense of its sequence composition) reduces the accumulated mismatch
  without suppressing current-task fitting.
- Code paths: `src/approach/bicyc_lebt.py` (A-map creation, optimizer,
  scheduler, `_adapt_routed`), `src/approach/h6_affine_support.py` (A anchor),
  `src/approach/h6_invariant_ops.py`.
- Telemetry to record: A optimizer creation/reset counters, effective A
  optimization steps per boundary, A parameter/update norms, scheduler state
  at boundary entry/exit.
- Falsifier: no measurable change in A-step continuity/update norms or
  old-Gaussian mean displacement vs baseline, or A_last/A_inc degrade while
  F_last improves on the 10ep 2-seed screen.

### C. Composition-aware Gaussian transport (key `transport_composition`)

- Evidence: QMC-GC (R344) 30ep seed means: P3 F gap −0.373, P0 A_last +0.233;
  R368 foundation still fails P3 F_last at 10ep (−0.23); transport operations
  grow from 450 (P0) to 950 (P3) (R358).
- Starting hypothesis: each moment closure projects a non-Gaussian
  intermediate back to a Gaussian, and the closure residuals compound across
  boundaries; a composition-aware closure (accumulated Jacobian / second-order
  residual accumulator) should reduce old-class decision drift.
- Code paths: `src/approach/pgq_state.py` (`qmc_gaussian_closure`),
  `src/approach/bicyc_lebt.py`, `src/approach/h6_invariant_ops.py`.
- Falsifier: lower closure residual with unchanged or worse old-class routing
  accuracy / terminal coverage.

### D. Discriminative LEBT geometry (key `lebt_basis_geometry`)

- Evidence: C003 class-centre basis (R368) gives 10ep seed-0 A_last 18.86/8.84
  (P0/P3) with deltas +1.33/+1.42, but P3 F_last is −0.23 and basis
  rank/eigenvalue drift across boundaries has not been controlled.
- Starting hypothesis: old/new class separability degrades because the basis
  rotates and loses rank as new class centres are appended; rank-stabilised or
  rotation-damped basis updates should keep routing geometry aligned.
- Code paths: `src/approach/lebt_controller.py` (C003 basis, `efm_grad`),
  `src/approach/bicyc_lebt.py`, `src/approach/bicyc_lebt_apg.py`.
- Falsifier: basis rank/eigenvalue spectrum unchanged or worse old-class
  routing accuracy; gains only on the newest tasks with terminal coverage loss.

### E. APG long-horizon readout exposure (key `apg_long_horizon`)

- Evidence: R358 APG routed batches 2040 (P0) vs 3360 (P3) at 30ep; R374 arms
  not differentiated at 30ep; R371 SGCP 200ep A_last dropped −1.247/−0.220.
- Starting hypothesis: APG refresh recalibration progressively overrides
  directions protected by old-class transport; state-aware refresh protection
  should stabilise old-task readout without disabling native APG.
- Code paths: `src/approach/bicyc_lebt_apg.py`, `src/approach/bicyc_lebt.py`,
  `src/approach/pgq_state.py`.
- Falsifier: APG refresh counters unchanged per stride, or performance changes
  disappear when APG is frozen (ON/OFF ablation).

### F. Open direction (key `open_direction`)

Any new source-grounded mechanism that is not a re-parameterisation of the
affine anchor or an already-falsified loss. Must state how it differs from
prior attempts and which code paths it changes.

### B. Affine/support anchor (key `affine_support_anchor`) — already explored

C001–C004 all belong to this family (paired-data ridge-affine anchor on old
class centres, its covariance-aware extension). C001 kept the anchor at 10ep
seed-0 (`search_score` 1.0803) but failed 30ep (P0 A_last −0.233, coverage
4/10); C002/C003 also failed 30ep or were superseded by the 2-seed amendment.
Revisit only with a materially new mathematical idea or as a controlled
ablation, and record the reason in the candidate card.

## Historical failures (do not repeat verbatim)

- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling seed 2.

## Candidate card requirements

Each iteration still writes a candidate card
(`research/h6_autoresearch/candidate_cards/<cid>-iterNN-<slug>.md`) with the
template in `tools/autoresearch/WORKER_GUIDE.md`, and explicitly lists the
direction key it belongs to.
