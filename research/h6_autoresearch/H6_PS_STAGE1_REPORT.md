# H6 Plasticity Sidecar v1 — Stage 1 Report (10ep seed0, P0/P3)

**Candidate:** `executor/h6-ps-v1` @ `7abd37fb5190d37f94e7a46c973bf97327767dd1` (base `98630fa4`, variant `H6_PS`, λ_PS=0.5).
**User release:** explicit Stage 1 GPU launch; GPU6/7, Controller C143 work untouched (≤8 cards, no interference).
**Verdict:** **STOP AFTER STAGE 1 — strict gate FAILED on P3** (Channel A 80% and Channel B tail both fail on P3). P0 passes Channel A. No tuning, no Stage 2/30ep.

| protocol | A_last (cand/B0/Δ) | A_inc (cand/B0/Δ) | F_last (cand/B0/ΔF) | terminal coverage | Channel A (80%) | Channel B tail |
|---|---|---|---|---|---|---|
| P0 | 19.50 / 17.53 / **+1.97** | 30.793 / 30.094 / **+0.699** | 8.70 / 10.24 / **−1.54** | **9/10** (≥8) | **PASS** | FAIL (TailI −0.433) |
| P3 | 7.82 / 7.42 / **+0.40** | 21.528 / 20.947 / **+0.581** | 13.34 / 12.78 / **+0.56 (worse)** | **10/20** (<16) | **FAIL** | FAIL (TailD −0.233, coverage 3/6) |

Runs: `H6PS_10_P0_s0` rc=0 1075.6s; `H6PS_10_P3_s0` rc=0 3025.2s. Paired official B0: `tools/autoresearch/reference/b0_10ep.json` seed0. Tail: P0 TailI −0.433 / TailD +0.467 / TailCoverage 2/3; P3 TailI +0.133 / TailD −0.233 / TailCoverage 3/6.

## Sidecar / gate diagnostics (design §3.7 limitation observed)
- P0: 10 sidecars, 2,450,560 params, **Gaussian gate valid in 1/10 sidecars**; per-class margin calibration valid in 38/100 classes.
- P3: 20 sidecars, 4,901,120 params, **Gaussian gate valid in 3/20 sidecars**; per-class margin calibration valid in 42/100 classes.
- Most task-boundary gates were disabled fail-closed because `γ=q50(owned) ≤ α=q99(null)+ε` (e.g. P0 task1 α=139.75 > γ=108.59). This is the exact failure mode anticipated in design §3.7: the H6 raw Gaussian memory cannot provide a clean non-owned/owned separation as the seen-class set grows, so sidecars on later tasks contribute no residual. No gate weakening, no parameter tuning, no replay was introduced.

## Stop & handoff
Per taskbook §5 failure policy: terminal for this candidate identity; do not edit source/config and rerun, do not advance to 30ep/200ep. Report returned to Brain with full per-task matrices, sidecar manifests and gate diagnostics for adjudication of the Gaussian-gate design.

Artifacts: `_h6ps_audit/stage1/` (`stage1_results.json`, `stage1_terminal_deltas.csv`, `manifest_stage1.json`, `driver_stage1.log`, 2 run logs); server `runs/H6PS_10_{P0,P3}_s0/`, `h6ps_runs/`.
