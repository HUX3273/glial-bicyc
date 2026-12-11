# H6-TEMA1B Minimal Smoke — Final Negative Result

**Decision:** `STRUCTURAL_REPAIR_PASS_PERFORMANCE_FAIL`; stop TEMA1B expansion.
**Execution HEAD:** `d2a47313c39f21b8595717e75f8d20e6a1a61a7d`
**Branch:** `h6-generalization-tema-v1b`
**Budget:** seed 0, 30 epochs/task, T=10, P0/P1.
**Runs:** 4/4 completed (two same-commit H6 controls, two TEMA1B candidates).

This report records the Executor evidence returned to Brain. It does not authorize further training.

## 1. Paired metrics

| Protocol | Method | A_last | A_inc | F_last | F_old |
|---|---|---:|---:|---:|---:|
| P0 | H6 control | 36.20 | 46.00 | 9.80 | 10.89 |
| P0 | H6-TEMA1B | 33.64 | 44.69 | 11.05 | 12.28 |
| P0 | Candidate - control | -2.56 | -1.31 | +1.25 | +1.39 |
| P1 | H6 control | 35.04 | 45.52 | 10.48 | 11.64 |
| P1 | H6-TEMA1B | 33.23 | 43.95 | 10.72 | 11.91 |
| P1 | Candidate - control | -1.81 | -1.57 | +0.24 | +0.27 |

Both candidate protocols are worse than their same-commit H6 controls on all three official metrics: A_last and A_inc decrease, while F_last increases.

P0 H6 control matches the historical 36.20/46.00/9.80 result. P1 control differs from the historical RPB P1 H6 reference (35.79/45.65/9.86), so all candidate comparisons use the current same-commit paired control.

## 2. Old-task outcomes

Mean final accuracy across old tasks 0-8:
- P0: 36.02 -> 33.56 (-2.47 pp).
- P0 excluding task 0: 34.91 -> 31.44 (-3.48 pp).
- P1: 34.68 -> 32.79 (-1.89 pp).
- P1 excluding task 0: 34.49 -> 31.66 (-2.83 pp).

Minimum old-task final accuracy:
- P0: 19.90 -> 18.60.
- P1: 23.40 -> 22.80.

Task 0 improved by exactly +5.6 pp in both protocols:
- P0: 44.9 -> 50.5.
- P1: 36.2 -> 41.8.

However, every non-task-0 task declined: 9/9 in P0 and 9/9 in P1 (18/18 total).
- P0 deltas: +5.6, -1.3, -4.1, -2.3, -1.8, -6.4, -3.2, -4.4, -4.3, -3.4.
- P1 deltas: +5.6, -0.6, -1.5, -3.7, -2.0, -2.9, -3.8, -4.2, -3.9, -1.1.

This is not broad old-knowledge protection. It is a task-0-specific redistribution accompanied by lower A_inc.

## 3. Runtime and identity audit

- All 4 runs: COMPLETED, seed 0, 30ep/task, 10 tasks.
- Execution HEAD: `d2a47313c39f21b8595717e75f8d20e6a1a61a7d`.
- Candidate environment: exactly `GLIA_H6_TEACHER_EMA_V1B=1`; legacy switch absent.
- Profile SHA256: `d3ca8487032c178ef071dcb5062a77dbd9165ca90e14ef8e661e2a7aab8e3d09`.
- Base config hash: `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`.
- H6 config hash: `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6`.
- TEMA1B config hash: `72c57c5b3ce13a2aad9cb6dff6db00343c8ce3810e9c45d595c4ea36b2ac08eb`.
- P0 class-order SHA: `997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e`.
- P1 class-order SHA: `f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4`.
- Source manifest file SHA: `2ba94bec828e9c1a02e92ba3f2498395b4006d4add3c91973cc33c4d4ab5e8bd`; internal canonical SHA `07a00ae23901330c0bc66ebbd49a94a362725b950328a5568d376963fdb709b8`; 164 files, 4/4 consistent.
- Official source manifest SHA: `dafa7fa9690f784490a0fbaf43cecb7493ebdd8ed24a59c1b7c1403a8291a244`; 10 entries, 0 failed.
- Candidate structural gate: 18/18 true for both protocols.

The initialization-time `summary.json.actual_attrs` snapshot predates task-1 creation of `kd_teacher`; its empty teacher records and `h6_teacher_separate=false` are expected. The authoritative runtime record is `audit/teacher_ema_runtime.json`.

## 4. Teacher and alignment diagnostics

Both candidate runtime audits report:
- `passed=true`;
- decay = 0.8824969025845955 = exp(-1/8);
- final task-0 teacher coefficient = 0.3678794411714425 = exp(-1);
- old_model reserved for prototype transport;
- kd_teacher used only in KD feature path;
- one teacher update per incremental task;
- 9 teacher records: task 1 initialized from task 0; tasks 2-9 EMA updates;
- task 1 identity alignment; tasks 2-9 use 1024 current-task images.

Alignment:
- P0 task 2->9 scale: 1.0836 -> 1.2958; relative RMSE: 0.2196 -> 0.1512; orthogonality error about 1.5e-14 to 1.8e-14.
- P1 task 2->9 scale: 1.1439 -> 1.2748; relative RMSE: 0.1830 -> 0.1577; orthogonality error about 1.6e-14 to 1.8e-14.

These residuals are measured on current-task calibration samples. They do not establish old-class alignment.

## 5. Official B0 reference (secondary)

- P0 B0: 33.12 / 41.64 / 8.52 / 9.47; candidate delta: +0.52 / +3.05 / +2.53 / +2.81.
- P1 B0: 31.81 / 41.49 / 9.68 / 10.76; candidate delta: +1.42 / +2.46 / +1.04 / +1.16.

Candidate accuracy is closer to B0, but both forgetting metrics are worse. P0 B0's legacy seed metadata lacks explicit class-order SHA and is secondary reference only; P1 reference identity is verified.

## 6. Brain decision

TEMA1B successfully repaired the TEMA v1 role/coordinate-space bug, but the EMA teacher plus current-task Procrustes alignment does not improve old-task retention or official metrics. The candidate concentrates benefit on task 0 while reducing accuracy on every other old task and reducing A_inc.

**Stop TEMA1B.** No P0/P1 three-seed validation, P2/P3 candidate, 24-run matrix, 200ep, EMA decay search, or autoresearch. Do not add another teacher/controller to rescue this result.

The next research direction must be derived from the H6/BiCyc internal update and prototype-transport mapping, informed by full literature review. This negative result is evidence against using a smoothed historical teacher with current-task-only Procrustes as a general retention solution.
