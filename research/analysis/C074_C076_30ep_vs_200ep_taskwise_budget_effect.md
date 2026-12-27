# C074/C076 budget-matched taskwise comparison: long-budget acquisition collapse

Date: 2026-12-27
Evidence: `autoresearch-evidence` @ `5ad619ecc3d090bd404731eb442e0368f159db5b`
Comparator: B0-H6WEIGHT (not official B0)
All 30ep results are seed0 only; C074 200ep has seeds0/1.

## 1. Main finding

The C074 late-task immediate acquisition deficit is **not present at 30ep at the same severity**. It emerges between 30ep and 200ep, most sharply after T11.

For P3 T11–T19:
- C074 30ep seed0 mean immediate gap: **+1.53 pp** (7/9 tasks positive, 2/9 negative).
- C076 30ep seed0 mean immediate gap: **+1.44 pp** (6/9 positive, 2/9 negative, 1 tie).
- C074 200ep mean over seeds0/1: **−14.78 pp** (all 18 seed-task cells negative).

The T11 gap is almost unchanged (-4.6 pp at 30ep vs -4.9 pp at 200ep mean). The large divergence begins at T12:
- C074 30ep T12–T19 mean immediate gap: +2.30 pp.
- C074 200ep T12–T19 mean immediate gap: −16.01 pp.
- Difference: −18.31 pp.

Thus class count alone cannot explain the phenomenon: C074 at 30ep sees the same P3 task sequence and does not show the severe T12–T19 acquisition collapse. The failure is associated with the longer training budget / long-run trajectory, or an interaction between budget and stream state.

## 2. Taskwise immediate acquisition comparison

All values are candidate minus paired B0-H6WEIGHT, percentage points.

| Task | C074 30ep s0 | C076 30ep s0 | C074 200ep mean s0/s1 |
|---|---:|---:|---:|
| T11 | -4.6 | -5.6 | -4.9 |
| T12 | +2.0 | +2.0 | -17.7 |
| T13 | -2.2 | -2.2 | -11.9 |
| T14 | +5.8 | +6.8 | -13.3 |
| T15 | +1.8 | +2.0 | -11.7 |
| T16 | +3.0 | +2.8 | -16.6 |
| T17 | +4.8 | +4.4 | -14.9 |
| T18 | +0.8 | 0.0 | -19.3 |
| T19 | +2.4 | +2.8 | -22.7 |

The largest budget-associated drops are T19 (-25.1 pp), T18 (-20.1), T12 (-19.7), T17 (-19.7), T16 (-19.6), and T14 (-19.1). The transition is not a simple smooth decline by task index.

## 3. Post-task trajectory comparison

| Quantity, P3 T11–T19 mean | C074 30ep s0 | C076 30ep s0 | C074 200ep mean s0/s1 |
|---|---:|---:|---:|
| Immediate gap I | +1.53 | +1.44 | -14.78 |
| Candidate own post-change P_C | -1.31 | -1.49 | -0.50 |
| Relative post-training advantage R | +2.42 | +2.24 | +10.14 |
| Terminal gap D | +3.96 | +3.69 | -4.63 |

At 200ep, the relative post-training advantage is much larger, but the candidate's own mean post-change is not substantially more positive. The larger R mostly reflects the baseline's more negative subsequent trajectory. Candidate-own gains remain task-selective:
- C074 30ep: positive P_C on T17–T19 (3/9).
- C074 200ep: positive P_C on T16–T19 (4/9), both seeds.

This is why R must not be called “recovery” when P_C is non-positive. The long-budget candidate has a more favorable relative later trajectory, but its much worse immediate acquisition dominates the terminal result.

## 4. C076 VMMP: taskwise signal, not a long-budget solution yet

C076 adds the view-matched two-component mixture prototype/readout state to C074. Both 30ep candidates use the same stage-config hash `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`, same frozen H6 base, same seed0, and identical B0-H6WEIGHT P3 baseline matrix.

P3 30ep:
- C074: A_last +2.41, A_inc +1.192, F_last +0.52; terminal coverage **14/20**.
- C076: A_last +2.29, A_inc +1.138, F_last +0.48; terminal coverage **18/20**.

The aggregate metrics are almost unchanged (C076 is slightly lower on A_last/A_inc), but C076 has four more terminal tasks at or above B0-H6WEIGHT. This is a relevant taskwise-distribution improvement and matches the user's preference not to judge only aggregate means.

However:
- C076's immediate acquisition mean is essentially unchanged from C074 at 30ep (+1.44 vs +1.53 pp).
- P0 30ep still fails the strict screen: coverage 7/10 and F_last delta -0.35.
- C076 has no 200ep result in the inspected evidence.

Therefore VMMP is a useful readout/taskwise asset to preserve and investigate, but it does not explain or solve the 30→200ep acquisition collapse. Do not authorize 200ep solely from its P3 coverage.

## 5. What the 200ep telemetry does and does not establish

C074 200ep APG batch telemetry shows:
- full (P) spectrum broadly stable over P3 T11–T20 (minimum eigenvalue around 0.60, maximum around 0.988, trace around 59/64);
- CE feature-gradient norm after APG around 0.815–0.898 of its pre-APG norm;
- KD/distillation feature-gradient norm unchanged by the `plastic` APG route;
- KD norm is often comparable to or larger than the post-APG CE norm;
- old-support refresh is active and the old-class between/within SNR declines with the number of old classes.

This does **not** support the simple explanation “APG scalar attenuation progressively gets stronger as tasks accumulate.” It leaves at least three live possibilities:
1. a directional conflict between current-task CE and old-task KD gradients, amplified by longer per-task training;
2. overlap between current-task discriminative directions and the old-support subspace protected by APG/LEBT;
3. long-budget feature/readout/Gaussian-state drift that harms the diagonal task evaluation even though later-task updates partially improve relative trajectories.

The archived C074 200ep logs lack gradient direction cosine and current-task Fisher projections. The 30ep bundles record nonzero APG/LEBT/PGQ diagnostic counts but do not currently export the raw telemetry files. Those are the next read-only data to recover.

## 6. Research decision

The mainline should now be framed as:

**Prevent long-budget collapse of current-task acquisition while preserving the favorable later-task relative trajectory.**

Do not start by globally weakening APG or LEBT. The evidence says the APG operator's scalar spectrum is stable, while CE/KD gradient magnitudes are comparable and their directions are unknown. The most informative next data are the existing C074/C076 30ep APG/LEBT/PGQ logs, which allow a budget-matched comparison with C074 200ep without another training run.

If those logs show the same APG spectrum but increasing CE/KD opposition or stronger old-support overlap at 200ep, design a targeted H6-internal update allocation. If not, investigate the Gaussian/readout state trajectory, retaining VMMP as a possible taskwise improvement.

## 7. Provenance

- C074 30ep P3 matrices/metrics: `research/h6_autoresearch/candidates/C074/30ep/per_seed/P3/seed0/`.
- C076 30ep P3 matrices/metrics: `research/h6_autoresearch/candidates/C076/30ep/per_seed/P3/seed0/`.
- C074 200ep matrices/decomposition/telemetry: `research/h6_autoresearch/candidates/C074/200ep/`.
- C074 30ep run root: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/30ep/P3_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR30ep_3e2b536_P3_s0`.
- C076 30ep run root: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/6cbba1d98c55/30ep/P3_s0/attempt1/H6-RESET_s0_6cbba1d98c55_0d81adeab69c_AR30ep_6cbba1d_P3_s0`.
