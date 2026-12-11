# H6-Generalization experiment ledger

## Frozen reference identities

| Item | Identity |
|---|---|
| H6 code | `e7b2946509eefe699e0246096dbd840a49a40476` |
| H6 base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| H6 profile | `FSCCL76/protocol/H6_EFF_PROFILE.json` |
| P3 phase-20 profile hash | `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4` |
| Official BiCyc source | upstream `73c9717621cfdb9d47d2a07b74809b1c2156a046`, source tree `1cd31939d51b4733f4c7b15c71537ae6e3eabd86` |

## Completed evidence (reuse; do not rerun)

| ID | Protocol | Budget | Seeds | Result | Reuse |
|---|---|---:|---:|---|---|
| P0-B0 | CIFAR-100 canonical T10 | 200ep | 0–4 | A_last=52.066, A_inc=66.854, F9=16.431 / F10=14.788 | R0 reuse; R1 re-audit pending |
| P0-H6 | CIFAR-100 canonical T10 | 200ep | 0–2 | A_last=53.317, A_inc=67.593, F9=15.863 / F10=14.277 | R0 reuse; R1 re-audit pending |
| P0-B0/H6-30 | CIFAR-100 canonical T10 | 30ep | 0–2 | B0 33.460/42.300/F10 8.840; H6 34.503/43.247/F10 8.743 | Verified |
| P1-B0/H6 | CIFAR-100 permutation T10 | 30ep | 0–2 | B0 32.410/41.760/F9 10.389/F10 9.350; H6 35.790/45.650/F9 10.956/F10 9.860 | 18-run metric audit; R0 snapshot follow-up |
| P2-B0/H6 | CIFAR-100 permutation T10 | 30ep | 0–2 | B0 30.850/41.020/F9 11.300/F10 10.170; H6 33.890/44.777/F9 12.096/F10 10.887 | 18-run metric audit; R0 snapshot follow-up |
| P3-B0/H6 | CIFAR-100 canonical T20 | 30ep | 0–2 | B0 19.190/29.653/F19 11.014/F20 10.463; H6 22.157/34.713/F19 13.218/F20 12.557 | 18-run metric audit; R0 snapshot follow-up |
| Stage2R base report (R0) | Offline metric/provenance audit | — | — | 18/18 raw metric recomputations and 8/8 P0 reuse checks were reported; Brain later identified incomplete input snapshot coverage and missing fail-closed checks | Metrics accepted; R1 code hardening complete (33/33 CPU tests); full server-evidence re-audit pending |
| H6-TCR-v1 | P0–P3, seeds 0–2 | 30ep | 0–2 | 12/12 runs completed; P1–P3 same-code comparison is null (ΔA_last −0.01/−0.13/−0.01; ΔF_last −0.10/−0.06/−0.05); P0 control is cross-build and diverges at task 5, so not attributable | `RESULTS_H6_TCR_V1_20261210/`; descriptive only, not a Gate |

P0 30ep and 200ep references are H6-RESET/H6_eff with IUSM off. Do not substitute H6-IUSM results. P0 30ep Forget was originally reported as F10; recompute F9 from the archived matrix for apples-to-apples old-task comparisons.

## Stage2R aggregate H6 results

| Protocol | H6 (A_{last}) | H6 (A_{inc}) | H6 Forget | B0 Forget | ΔForget |
|---|---:|---:|---:|---:|---:|
| P1 T10 permutation | 35.790 | 45.650 | F9 10.956 / F10 9.860 | F9 10.389 / F10 9.350 | +0.567 F9 |
| P2 T10 permutation | 33.890 | 44.777 | F9 12.096 / F10 10.887 | F9 11.300 / F10 10.170 | +0.796 F9 |
| P3 T20 canonical | 22.157 | 34.713 | F19 13.218 / F20 12.557 | F19 11.014 / F20 10.463 | +2.204 F19 |

P1/P2/P3 H6 has higher aggregate accuracy but worse old-task forgetting than B0. This is the target trade-off for H6-Generalization.

## Task0 evidence

- P0 canonical T10/200ep, paired seeds 0–2: H6 final (62.70) vs B0 (58.43), Δ=+4.27pp; H6 forgetting is 4.27pp lower.
- P0 canonical T10/30ep is protocol-matched; use the P0 B0 reference for P0 task-0 deltas.
- P1/P2/P3 task-0 deltas against B0 in the EWK/EAPG archives are **not valid**: those files reused P0 canonical T10 B0 rows for P1/P2/P3. See `RESULTS_H6_EAPG_V1_20261211/ERRATUM_PROTOCOL_MATCHED_B0.md`.
- P1/P2/P3 paired candidate-vs-H6 task-0 deltas remain valid when both arms use the same protocol. The previously quoted P3 −14.07pp B0 gap is withdrawn; it came from the mismatched P0/T10 B0 reference.


## Protocol and data fingerprints

| Protocol | Task structure | Flat class-order SHA256 |
|---|---|---|
| P0 canonical | T10, 10×10 | `997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e` |
| P1 permutation A | T10, 10×10 | `f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4` |
| P2 permutation B | T10, 10×10 | `3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297` |
| P3 canonical | T20, 20×5 | `997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e` |

- Data train MD5: `16019d7e3df5f24257cddd939b257f8d`
- Data test MD5: `f0ef6b0ae62326f3e7ffdfab6717acfc`
- Loader: `official_loader_v1` (RandomCrop + RandomHorizontalFlip + TrivialAugmentWide + ToTensor + Normalize).
- The Stage2R base report and JSON contain the per-run raw identities and paired matrices; reuse those artifacts rather than regenerating controls. Important provenance caveat: the subsequent Brain source review found that the original snapshot did not include every file read (including CIFAR files, phase_summary, H6 profile and loader/config sources), and H6 batch-size validation could skip missing args files. The Stage2R-R1 code hardening is now implemented and 33/33 CPU tests pass. The full read-only re-audit against server evidence is still pending. Therefore the metrics are usable as archived historical controls, but do not describe the original R0 input snapshot as fully closed until the executor produces the R1 report.

## H6-TCR v1 30ep candidate matrix (2026-12-10)

12/12 candidate runs completed (`P0–P3 × seeds 0/1/2`, 30ep/task, batch 256), all with `task_proj_runtime.passed=true`, clean repo at `31ea698`, candidate profile SHA `4e3a5cea…`, and the frozen class-order/data hashes. Full report and machine-readable aggregate are in `RESULTS_H6_TCR_V1_20261210/`.

A same-baseline-path comparison is available only for P1/P2/P3 (Stage2 `ee9a32b` controls with TCR off). The `ee9a32b..31ea698` training-path diff sits behind `is_tcr` guards, and the `has_global` operator branch is algebraically equivalent, so the archived controls remain valid. There H6-TCR v1 is effectively neutral: ΔA_last = −0.01 / −0.13 / −0.01 pp, ΔA_inc = −0.11 / −0.18 / −0.06 pp, ΔF_last = −0.10 / −0.06 / −0.05 pp. All three seeds move in the same direction on Forget, but the magnitude is below 0.2 pp and no accuracy gain appears.

P0 uses the FSCCL-61 `h6eff_30ep` control. Its diag matches the candidate bit-for-bit through task 4, then diverges at task 5 (task0 row5 60.53 vs 53.17), before the APG router can act (start task 6). The P0 control is therefore a cross-build reference, not a same-code comparator; P0 deltas are descriptive and must not be attributed to H6-TCR.

## Stage2R-R1 server re-audit (2026-12-10)

`runs_fsccl76/stage2r_r1_audit_20261210.json`: 18/18 30ep runs VALID; 125 registered inputs read with `unchanged=true`, no missing files; Official B0 5/5 `REUSE_VERIFIED`. H6 P0 is 0/3 `REUSE_REJECTED`, with the sole failing item `batch_size_cross_check` (`run_record.argv` omits `--batch-size`; the args dump records 256). Metrics are unaffected; the H6 reuse label needs a Brain ruling on strict dual-source vs "argv silence is not conflict".

## Not run / not authorized

- H6-TCR v1 30ep candidate matrix has been executed (12 runs); no H6-TCR 200ep run has been launched.
- No H6-Generalization 200ep candidate run has been authorized.
- No new ImageNet-100 or CUB-200 run has been launched.
- Historical negative mechanisms (ECAF/ECAFR families, LCCFM/FSCCL controller branches, IUSM independent increment) are not candidate starting points for this line. H6 is the base.


## Brain direction update — H6-Generalization objective clarified (2026-12-10)

The actual target is one generalized modification of H6 that exceeds official BiCyc on all three paper metrics in every tested task protocol: A_last higher, A_inc higher, F_last lower. The research is not a search for a new mechanism family. H6 remains the method being generalized. A candidate that beats H6 but not official BiCyc on all three metrics is not a final success; a candidate that improves accuracy but worsens paper F_last is incomplete.

H6-TCR-v1 is classified as mechanism-active but performance-neutral on same-path P1/P2/P3. Stop TCR parameter tuning; do not carry its task-similarity projector into the next candidate.

## H6-RAS v1 (next validation candidate; not yet trained)

H6-RAS modifies only the existing H6 per-task multiplier on L_bi, using actual old/new class counts from task_offset:

- reference old/new ratio = 5.0 (H6 original T10 LEBT onset);
- gain = min(1.5, 1 + 0.35 * log(max(1, ratio / 5.0)));
- final task scale = frozen H6 scale × gain.

This preserves H6's loss, model, LEBT/APG routes, optimizer, loader and official BiCyc source. It is an internal protocol-normalization of H6's existing bidirectional-distillation budget, not a new module.

Implementation and profile:
- branch: h6-generalization-v2
- implementation: src/approach/bicyc_lebt_apg.py
- runner method: H6-RAS in FSCCL76/run_protocol.py
- profile: H6_GENERALIZATION/profiles/h6_ras_v1.json
- research rationale: H6_GENERALIZATION/H6_RAS_RESEARCH_DIRECTION.md
- executor taskbook: H6_GENERALIZATION/EXECUTOR_TASKBOOK_RAS_V1.md
- unit tests: tests/test_h6_retention_schedule.py

No H6-RAS training has been authorized or launched yet. The next authorized validation is 12 candidate runs P0-P3 × seeds 0-2 at 30ep/task plus 3 same-commit P0 H6 controls. Reuse audited B0 and same-path P1/P2/P3 H6 controls. No 200ep or cross-dataset runs until Brain reviews the complete matrix.

## H6-RAS v1 validation result (2026-12-11)

Executed at `h6-generalization-v2` @ `0f12790b61cbe3d7915821dc69afac4500d07773`, 30ep/task, CIFAR-100 P0–P3, seeds 0/1/2. The 12 candidates and 3 same-commit P0 H6 controls are `COMPLETED`; the fail-closed audit is `ok=true` with 0 error. Report: `H6_GENERALIZATION/RESULTS_H6_RAS_V1_20261211/RESULTS_H6_RAS_V1.md`.

Mean over 3 seeds (A_last / A_inc / F_last):

| protocol | H6-RAS | H6 | official B0 |
|---|---|---|---|
| P0 | 36.46 / 46.47 / 10.01 | 36.48 / 46.52 / 10.04 | 33.46 / 42.30 / 8.84 |
| P1 | 35.77 / 45.56 / 9.79 | 35.79 / 45.65 / 9.86 | 32.41 / 41.76 / 9.35 |
| P2 | 33.78 / 44.66 / 10.88 | 33.89 / 44.78 / 10.89 | 30.85 / 41.02 / 10.17 |
| P3 | 21.90 / 34.38 / 12.49 | 22.16 / 34.71 / 12.56 | 19.19 / 29.65 / 10.46 |

Against official B0, A_last/A_inc are higher in all four protocols, but F_last is worse in all four (+1.17/+0.44/+0.71/+2.02 pp); the three-metric target is not met. Against H6, RAS is slightly lower on A_last/A_inc and only marginally lower on F_last, with F_last improving in 2/3 seeds. H6-RAS v1 is therefore mechanism-active but performance-insufficient. Do not promote to 200ep or autoresearch. Next iteration should modify H6's existing APG old-class projection budget using the real old/new class ratio (or a joint L_bi+APG allocation), not increase L_bi alone.

Engineering note: the first launch at `7d8e683` failed at task 0 because the live `task_offset` prefix has length `t+1`, not `t+2`. Commit `0f12790` adds `build_observed_task_offsets()` to close the current interval with the actual incoming class count; the formula is unchanged. Tests after the fix: 48/48. The 3 P0 H6 controls were rerun at `0f12790` and reproduce the `7d8e683` control metrics exactly.


## H6-RPB v1 — ratio-preserving APG old-projection budget (design/implementation; no training)

H6-RAS v1 established that increasing only the global \(L_{bi}\) budget is not enough: accuracy rises over B0 while paper \(F_{last}\) worsens across all P0-P3. The next candidate therefore isolates H6's existing APG old-class projection rather than jointly changing LEBT and APG.

The existing H6 old-class projector uses the top 16 SVD directions of stored old-class means and \(\lambda=0.5\), yielding a fixed trace budget \(\lambda k=8\). H6-RPB widens the projected subspace as the observed old/new class ratio grows, while lowering per-direction strength to preserve the same trace budget:

- \(r_t=N_{old,t}/N_{new,t}\), reference \(r_{ref}=6.0\) (60 old / 10 new at canonical T10 APG onset);
- \(k_{req,t}=\max(16,\lfloor16r_t/6+0.5\rfloor)\);
- \(k_t=\min(64,N_{old,t}-1,k_{req,t})\);
- \(\lambda_t=\min(1,8/k_t)\).

The old projector's existing mix 0.75, APG blend 0.10, APG start boundaries, online APG operator, LEBT loss/routing, all H6 base profile fields and official BiCyc source remain unchanged. No TCR, RAS, replay, new module or new loss is added.

Frozen expected active-task schedule:
- P0/P1/P2 T10 tasks 6-9: rank 16/19/21/24; strength 0.5000/0.4211/0.3810/0.3333.
- P3 T20 tasks 12-19: rank 32/35/37/40/43/45/48/51; strength 0.2500/0.2286/0.2162/0.2000/0.1860/0.1778/0.1667/0.1569.
- Every active task should realize \(\lambda_t \operatorname{rank}(Q_t)=8\); with the unchanged 0.75 old-projector mix, the nominal mixed contribution is 6.

Implementation branch: h6-generalization-rpb-v1. The helper/schedule lives in src/approach/bicyc_lebt_apg.py; FSCCL76/run_protocol.py recognizes H6-RPB and audits its per-task rank/strength, SVD rank, trace budget and final schedule JSON. Candidate profile: H6_GENERALIZATION/profiles/h6_rpb_v1.json. Research note: H6_GENERALIZATION/H6_RPB_RESEARCH_DIRECTION.md. Executor taskbook: H6_GENERALIZATION/EXECUTOR_TASKBOOK_RPB_V1.md. Unit tests: tests/test_h6_projection_budget.py.

Status at ledger update: implementation, candidate profile, research note, tests and taskbook are committed on the feature branch. Tests have **not** been run in the pinned server environment; no dry-run or training has been started. The next authorized work is the taskbook's preflight followed, only if preflight passes, by 12 same-commit H6 controls and 12 H6-RPB candidates (P0-P3 × seeds 0/1/2), 30ep/task. Reuse audited official B0 controls. No 200ep, autoresearch or other datasets.


## H6-RPB v1 validation result (2026-12-11)

Executed at `h6-generalization-rpb-v1` @ `03ec442496e31d315d1c0a63b3f239254c3bbb16`, 30ep/task, CIFAR-100 P0-P3, seeds 0/1/2. All 24 runs are `COMPLETED`; the fail-closed audit is `ok=true` with 12 candidates + 12 controls and 0 error. Report: `H6_GENERALIZATION/RESULTS_H6_RPB_V1_20261211/RESULTS_H6_RPB_V1.md`.

Mean over 3 seeds (A_last / A_inc / F_last):

| protocol | H6-RPB | H6 control | official B0 |
|---|---|---|---|
| P0 | 36.54 / 46.53 / 9.99 | 36.48 / 46.52 / 10.04 | 33.46 / 42.30 / 8.84 |
| P1 | 35.84 / 45.66 / 9.82 | 35.79 / 45.65 / 9.86 | 32.41 / 41.76 / 9.35 |
| P2 | 33.97 / 44.82 / 10.85 | 33.89 / 44.78 / 10.89 | 30.85 / 41.02 / 10.17 |
| P3 | 22.13 / 34.76 / 12.64 | 22.16 / 34.71 / 12.56 | 19.19 / 29.65 / 10.46 |

Against official B0, A_last/A_inc are higher in all four protocols, but F_last is worse in all four (+1.15/+0.47/+0.68/+2.17 pp); the three-metric target is not met. Against same-commit H6, P0/P1/P2 show only +0.05~+0.08 pp A_last and -0.04~-0.05 pp F_last, with inconsistent seed directions; P3 is -0.03 pp A_last and +0.08 pp F_last. The effect is below seed noise and does not establish a protocol-general improvement. H6-RPB v1 is therefore mechanism-active but performance-insufficient. Do not promote to 200ep, autoresearch, or parameter search. The next H6 modification must explain the P3 reversal rather than assume that wider projection rank at fixed trace is sufficient.

Engineering note: the 12 candidates' schedules match the frozen ranks/strengths exactly (P0/P1/P2: 16/19/21/24 at 0.5000/0.4211/0.3810/0.3333; P3: 32/35/37/40/43/45/48/51 at 0.2500/0.2286/0.2162/0.2000/0.1860/0.1778/0.1667/0.1569), every active basis rank equals the scheduled rank, and every effective trace is 8.0. The 9 P1/P2/P3 H6 controls reproduce the historical Stage2 H6 metrics exactly (0.0 difference at 10 decimals); the 3 P0 H6 controls reproduce the RAS `0f12790` controls exactly. No 200ep, autoresearch, other datasets, parameter search, or official BiCyc modification was performed.


## H6-EWK v1 — early-window KD anchor (design/implementation; validation not started)

### Two-round failure analysis

H6-RAS v1 and H6-RPB v1 were both mechanism-active but did not meet the all-three-metric target. They changed different mechanisms, but both concentrated their changes after the earliest old-teacher transitions:
- RAS kept T10 tasks 0–5 and T20 tasks 0–5 at the exact H6 scale; its first ratio-driven increases began at task 6.
- RPB changed APG rank/strength only from APG start (task 6 for T10, task 12 for T20), leaving earlier H6 projection settings untouched.

The per-task RPB paired aggregate exposes the shared failure signature. H6 task-0 final accuracy minus official B0 was -8.27 pp (P0), -9.13 pp (P1), -6.57 pp (P2), and -14.07 pp (P3). P3 task 1 was -4.53 pp and task 5 -2.40 pp, while many later tasks were above B0. The resulting aggregate pattern is higher A_last/A_inc but worse paper F_last. RPB changed task-0 final accuracy relative to H6 by only -0.03/-0.10/+0.13/-0.07 pp across P0–P3. RAS likewise did not produce a stable early-task rescue. The P3 RPB mean reversal versus H6 (-0.03 A_last, +0.08 F_last) is tiny relative to seed spread and should be described as near-zero, not as a robust harmful effect.

### H6-EWK hypothesis

Frozen H6 uses lambda_bi=2.95; the official B0 runner uses lambda_bi=5.0. H6-EWK tests whether the early retention gap is partly caused by weaker distillation during the first old-teacher transitions. It changes only H6's existing per-task scale:
- task 0 unchanged (no old teacher);
- tasks 1 through LEBT_START_TASK-1 use multiplier 5.0/2.95 times the frozen H6 task scale, giving effective lambda_bi=5.0 times that frozen scale;
- at and after LEBT_START_TASK, return exactly to frozen H6 scales and lambda_bi=2.95.

Thus P0/P1/P2 T10 change only tasks 1–4; P3 T20 changes only tasks 1–9. The coefficient is anchored to the existing official B0 runner, not searched. It is a bounded early-window allocation, not a global increase and not a repeat of RAS's late monotone old/new schedule. APG is unchanged. No new module, loss, controller, replay or exemplar is introduced.

Implementation branch: h6-generalization-ear-v1. Candidate profile: H6_GENERALIZATION/profiles/h6_ewk_v1.json. Research note: H6_GENERALIZATION/H6_EWK_RESEARCH_DIRECTION.md. Executor taskbook: H6_GENERALIZATION/EXECUTOR_TASKBOOK_EWK_V1.md. Tests: tests/test_h6_early_kd_schedule.py. Implementation is in src/approach/bicyc_lebt_apg.py; runner method and fail-closed audit are in FSCCL76/run_protocol.py. The constructor-visible H6 profile is intentionally unchanged; only the current task scale is installed at its own pre_train_process boundary, with future task scales left untouched.

Status at ledger update: files and code are committed on the feature branch, but the tests have **not** been run in the pinned server environment; no dry-run or training has started. Authorized next work is 59 pinned tests, 8 non-training dry-runs, then 12 same-commit H6 controls + 12 H6-EWK candidates (P0–P3 × seeds 0/1/2), 30ep/task. Reuse audited official B0 controls. No 200ep, autoresearch, coefficient search or other datasets.

## H6-EWK v1 validation result (2026-12-11)

Executed at `h6-generalization-ear-v1` @ `3307130775ad7b0309cc569c667485cdb33874f3`, 30ep/task, CIFAR-100 P0–P3, seeds 0/1/2. All 24 runs are `COMPLETED`; pinned preflight passed 59/59 tests and 8/8 dry-runs; the fail-closed audit is `ok=true` with 12 candidates + 12 same-commit controls and 0 error. Report: `H6_GENERALIZATION/RESULTS_H6_EWK_V1_20261211/RESULTS_H6_EWK_V1.md`.

Mean over 3 seeds (A_last / A_inc / F_last):

| protocol | H6-EWK | H6 control | official B0 |
|---|---|---|---|
| P0 | 35.650 / 45.170 / 9.520 | 36.477 / 46.520 / 10.043 | 33.460 / 42.300 / 8.840 |
| P1 | 35.137 / 44.777 / 9.640 | 35.790 / 45.650 / 9.860 | 32.410 / 41.760 / 9.350 |
| P2 | 33.180 / 43.780 / 10.600 | 33.890 / 44.777 / 10.887 | 30.850 / 41.020 / 10.170 |
| P3 | 21.593 / 33.970 / 12.377 | 22.157 / 34.713 / 12.557 | 19.190 / 29.653 / 10.463 |

Against official B0, A_last/A_inc remain higher in all four protocols, but paper F_last is still worse in all four (+0.680/+0.290/+0.430/+1.913 pp). Relative to same-commit H6, EWK reduces F_last by 0.523/0.220/0.287/0.180 pp but also reduces A_last by 0.827/0.653/0.710/0.563 pp; the F_last improvement is 3/3 seeds only in P0 and 2/3 in P1–P3. Task 0 final accuracy relative to H6 is +0.13/−0.07/+0.10/−0.67 pp, while the EWK−B0 task 0 gap remains −8.13/−9.20/−6.47/−14.73 pp. The early-window intervention did not repair the original task-0 retention gap, so the causal hypothesis is not supported.

Engineering note: 12/12 candidate runs record task 0 scale 1.0 / effective lambda_bi 2.95, task 1–LEBT_START−1 scale 1.6949152542 / effective lambda_bi 5.0, and LEBT_START onward scale 1.0 / effective lambda_bi 2.95. `h6_early_kd_runtime.passed=true`, schedule files are complete and match live records; RAS/RPB/TCR remain off. H6-EWK v1 is mechanism-active but performance-insufficient. Do not promote to 200ep, autoresearch, coefficient search, or other datasets.



## H6-EAPG v1 (next bounded validation; not yet trained)

H6-EWK v1 showed that raising early (L_{bi}) reduces forgetting relative to H6 but sacrifices (A_{last})/(A_{inc}), while leaving task-0 final accuracy essentially unchanged. The next isolated hypothesis is that the frozen H6 APG route starts too late to constrain the first plastic/CE updates after task 0.

H6-EAPG changes only the effective APG activation boundary from task 6 (T10) / task 12 (T20) to task 1. It uses the existing H6 transport-aware route: plastic/CE feature gradients pass through the unchanged APG operator; KD/transport gradients remain identity-routed. APG operator, old-class projector rank/strength/mix/blend, LEBT, optimizer, loader and official source are unchanged. The frozen H6/PHASE20 profile hashes remain unchanged; the candidate uses exactly one added key, `GLIA_H6_EARLY_APG_START_TASK=1`, applied to the approach instance after frozen policy application.

Implementation branch: `h6-generalization-eapg-v1`. Candidate profile: `H6_GENERALIZATION/profiles/h6_eapg_v1.json`. Research note: `H6_GENERALIZATION/H6_EAPG_RESEARCH_DIRECTION.md`. Executor taskbook: `H6_GENERALIZATION/EXECUTOR_TASKBOOK_EAPG_V1.md`. Runner method: `H6-EAPG`. Unit tests: `tests/test_h6_early_apg_start.py` (4 tests).

Runtime audit is designed to verify that the frozen base APG start remains 6/12 while the instance start is 1, and that every task 1..T−1 actually receives active plastic-channel routing. It records per-task route call counts; no training path is authorized if this audit cannot be established in dry-run/preflight.

**Status at implementation time (superseded by the validation result below):** implementation, candidate profile, research note, taskbook and unit tests are committed on the feature branch. Pinned server tests and dry-runs had not been executed; no training had started. Executor authorization is limited to the taskbook: 63 pinned tests, 8 non-training dry-runs, then only if all checks pass 12 same-commit H6 controls + 12 H6-EAPG candidates (P0–P3 × seeds 0/1/2), 30ep/task. Reuse audited official B0 references. No 200ep, autoresearch, parameter sweep or other datasets.


Implementation review update (2026-12-11): runner registration and fail-closed runtime audit are complete at HEAD `4d7be95cf54db0f50ce771eb967f56daff5337a4`. H6-EAPG is included in the H6 execution path; P3's PHASE20 wrapper accepts only the single early-start override while retaining the PHASE20 profile hash. The runner verifies active plastic-channel route calls on every task 1..T−1, zero active routing on task 0, the frozen APG/LEBT settings, and disabled competing schedules. GitHub reports no push-triggered workflow runs for this commit. Pinned `jittor_env` tests and dry-runs remain Executor work; no training has started.

## H6-EAPG v1 validation result (2026-12-11)

Executed at `h6-generalization-eapg-v1` @ `f20bdb34ef834051bf74d0a482c91803f1c705f9`, 30ep/task, CIFAR-100 P0–P3, seeds 0/1/2. All 24 runs are `COMPLETED`; pinned preflight passed 63/63 tests and 8/8 dry-runs; the fail-closed audit is `ok=true` with 12 candidates + 12 same-commit controls and 0 error. Report: `H6_GENERALIZATION/RESULTS_H6_EAPG_V1_20261211/RESULTS_H6_EAPG_V1.md`.

Mean over 3 seeds (A_last / A_inc / F_last):

| protocol | H6-EAPG | H6 control | official B0 |
|---|---|---|---|
| P0 | 36.320 / 46.020 / 9.700 | 36.477 / 46.520 / 10.043 | 33.460 / 42.300 / 8.840 |
| P1 | 35.703 / 45.110 / 9.407 | 35.790 / 45.650 / 9.860 | 32.410 / 41.760 / 9.350 |
| P2 | 33.753 / 44.193 / 10.440 | 33.890 / 44.777 / 10.887 | 30.850 / 41.020 / 10.170 |
| P3 | 22.067 / 34.230 / 12.163 | 22.157 / 34.713 / 12.557 | 19.190 / 29.653 / 10.463 |

Against official B0, A_last/A_inc remain higher in all four protocols, but paper F_last is still worse in all four (+0.860/+0.057/+0.270/+1.700 pp). Relative to same-commit H6, EAPG reduces F_last by 0.343/0.453/0.447/0.393 pp (3/3 seeds in every protocol) but also reduces A_last by 0.157/0.087/0.137/0.090 pp and A_inc by 0.500/0.540/0.583/0.483 pp. Task 0 final accuracy relative to H6 is −0.03/+0.47/+0.30/+1.27 pp, while the EAPG−B0 task 0 gap remains −8.30/−8.67/−6.27/−12.80 pp. Early APG routing therefore produces a small, consistent accuracy-for-forgetting trade against H6, but it does not close the B0 task-0 gap or meet the three-metric target.

Engineering note: 12/12 candidates record `effective_apg_start_task=1` with base APG start 6 (T10) / 12 (T20); task 0 has zero active route calls, and every task 1..T−1 has positive active plastic-channel routing (510 calls/task for P0–P2; 240 calls/task for P3, seed 0). `early_apg_runtime.passed=true`; APG/LEBT settings, task scales, profile hashes, data and class-order digests pass. RAS/RPB/EWK/TCR remain off. H6-EAPG v1 is mechanism-active but performance-insufficient. Do not promote to 200ep, autoresearch, parameter search, or other datasets.



## H6-TEMA v1 — historical teacher update rule (implementation; awaiting Executor)

H6-TEMA is the next H6-internal candidate. It changes only the refresh rule of the existing `old_model` teacher: initialize from task 0, then update the teacher once per later task using a horizon-normalized EMA of the immediately preceding student. The decay is `rho_T = exp(-1/(T-2))`, so the task-0 checkpoint retains coefficient `exp(-1)` in the final teacher for both T10 and T20. H6's losses, LEBT/APG operators and coefficients, optimizer and data path are frozen. No new trainable module or loss is added.

Implementation:
- branch: `h6-generalization-tema-v1`
- method: `H6-TEMA`
- profile: `H6_GENERALIZATION/profiles/h6_tema_v1.json`
- implementation: `src/approach/bicyc_lebt_apg.py`, `FSCCL76/run_protocol.py`
- tests: `tests/test_h6_teacher_ema.py`
- research note: `H6_GENERALIZATION/H6_TEMA_RESEARCH_DIRECTION.md`
- executor taskbook: `H6_GENERALIZATION/EXECUTOR_TASKBOOK_TEMA_V1.md`

**Status (2026-12-11, stopped):** preflight passed (py_compile + 4/4 TEMA tests + 8/8 dry-runs). The 24-run matrix was launched at `e771d97`; all 12 same-commit H6 controls are `COMPLETED`. Candidate seed 0 exposed a structural failure: P0/P1/P2 candidates are `COMPLETED` but collapse to the last task (A_last ≈ 6.76/8.07/7.64, F_last ≈ 58.64/57.59/57.01), and P3 candidate `FAILED` at task 12 with a non-positive-definite covariance. The matrix was stopped by the fail-closed condition. TEMA v1 as specified is not a viable candidate; see `H6_GENERALIZATION/RESULTS_H6_TEMA_V1_20261211/INCIDENT_TEMA_V1_20261211.md`. No further seeds, 200ep, autoresearch or parameter search were started.

### Benchmark reference correction (2026-12-11)

Review of `RESULTS_H6_EAPG_V1_20261211/runs.csv` shows the B0 rows for P1, P2 and P3 point to the same `cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{seed}` T10 canonical runs. P1 and P2 are different class permutations; P3 is T20×5. Those B0 rows are not protocol-matched. Therefore EAPG's within-protocol candidate-vs-H6 paired effects remain valid, and P0-vs-B0 is matched, but P1/P2/P3 candidate-vs-B0 conclusions are not valid acceptance evidence. Apply the same caution to any earlier matrix that reused those references. H6-TEMA's taskbook corrects this by running B0 under each exact protocol and class order before candidate evaluation.

### H6-TEMA v1 execution result (2026-12-11, stopped)

The TEMA matrix was stopped at candidate seed 0. Controls: 12/12 `COMPLETED`. Candidates: P0/P1/P2 s0 `COMPLETED`; P3 s0 `FAILED` at task 12 (`_LinAlgError` in `adapt_distributions`, old covariance not positive-definite). Candidate P0/P1/P2 s0 metrics are A_last 6.76/8.07/7.64, A_inc 65.40/65.66/64.65, paper F_last 58.64/57.59/57.01 — i.e. all old tasks collapse to near-zero and only the last task remains. The teacher EMA runtime audit passed (9 records, final task-0 weight \(e^{-1}\)), so the mechanism was active; the failure is semantic.

Root cause: official `adapt_distributions` uses `self.old_model(images)` as the adapter's old-feature source while `self.means/self.covs` live in the previous student's feature space. TEMA replaces `self.old_model` with the historical EMA teacher, so from task 2 onward the adapter source space and the prototype space differ. The adapter then transports old Gaussians in the wrong coordinates, destroying old-class prototypes. P3's non-positive-definite covariance is a downstream symptom. TEMA therefore changes more than KD: it violates the feature-space invariant of adaptation.

No further seeds, P3 rerun, 200ep, autoresearch, parameter search or other datasets were started. Evidence: `H6_GENERALIZATION/RESULTS_H6_TEMA_V1_20261211/INCIDENT_TEMA_V1_20261211.md`; server root `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1_20261211`. A corrected test of the historical-teacher hypothesis must keep `old_model` as the previous student for adaptation and use a separate `kd_teacher` only in `distill_bidirectional`; that is a new candidate requiring Brain authorization.


## H6-TEMA1B — separated KD teacher with coordinate alignment (implementation; smoke pending)

TEMA v1's incident exposed the actual invariant: `old_model` is both the KD reference and the previous-student feature source used by `adapt_distributions`; the old Gaussian prototypes are stored in that previous-student frame. Replacing `old_model` with a weight-EMA teacher destroys this invariant.

TEMA1B keeps `old_model` untouched for prototype adaptation and adds a distinct frozen `kd_teacher` for the KD path. Because the EMA teacher's raw feature coordinates can differ from the previous student's, it is not sufficient merely to use a second model: a no-label similarity-Procrustes map is fitted on at most 1024 evenly spaced images from the current task's training dataset, mapping the EMA teacher features into the current `old_model` frame. Task 1 uses identity alignment because teacher and old_model are identical. The map is a fixed rotation/reflection + global scale + translation, not a trainable module.

Code contract:
- `src/approach/bicyc_lebt_apg.py`: separate teacher, per-task EMA update, task-local Procrustes calibration, KD feature accessor, exact non-LEBT BiCyc objective using aligned teacher features.
- `src/approach/bicyc_lebt.py`: only the LEBT routed KD feature extraction uses `_h6_get_kd_features`; `_adapt_routed` deliberately remains `self.old_model(images)`.
- `FSCCL76/run_protocol.py`: new method `H6-TEMA1B`, one-key profile allowlist, fail-closed audit of teacher/update/alignment records.
- `tests/test_h6_teacher_ema_v1b.py`: eight focused mathematical/regression tests.
- profile: `H6_GENERALIZATION/profiles/h6_tema_v1b.json`
- design: `H6_GENERALIZATION/H6_TEMA1B_RESEARCH_DIRECTION.md`
- executor scope: `H6_GENERALIZATION/EXECUTOR_TASKBOOK_TEMA1B_SMOKE.md`

Branch: `h6-generalization-tema-v1b`, based on incident commit `47c7ea9e9858ddddc14f29990a8b0188d6ae6ecc`.

**Status:** implementation and smoke-only taskbook are committed. No pinned server compile, unit tests, dry-runs or training have been executed. Executor is authorized for compile + 8 unit tests + 8 dry-runs, then exactly up to four 30ep/task smoke runs: same-commit H6 controls P0/P1 seed 0 and H6-TEMA1B candidates P0/P1 seed 0. No other training is authorized. After those four runs, stop and return evidence to Brain; a full 24-run matrix requires a new decision.

Main uncertainty: the Procrustes alignment is calibrated on current-task unlabeled images. Whether this aligns historical teacher features well enough on old-class distributions is an empirical question. The alignment residual and scale are logged, not treated as proof of generalization.


## H6-TEMA1B minimal smoke — final negative result (2026-12-12)

Executed at the authorized smoke boundary using code HEAD `d2a47313c39f21b8595717e75f8d20e6a1a61a7d`: 4/4 runs completed, P0/P1 × H6/H6-TEMA1B, seed 0, 30ep/task. Full report: `H6_GENERALIZATION/RESULTS_H6_TEMA1B_SMOKE_20261211.md`.

| protocol | method | A_last | A_inc | F_last | F_old |
|---|---|---:|---:|---:|---:|
| P0 | H6 | 36.20 | 46.00 | 9.80 | 10.89 |
| P0 | H6-TEMA1B | 33.64 | 44.69 | 11.05 | 12.28 |
| P1 | H6 | 35.04 | 45.52 | 10.48 | 11.64 |
| P1 | H6-TEMA1B | 33.23 | 43.95 | 10.72 | 11.91 |

Both candidate protocols lose on all three official metrics against their same-commit H6 controls. Task 0 improves +5.6 pp in both protocols, but all 18 non-task-0 tasks decline. Old-task mean final accuracy decreases by 2.47 pp (P0) and 1.89 pp (P1). Runtime/identity audit passes 18/18; current-task Procrustes residuals are not evidence of old-class transfer.

**Decision:** `STRUCTURAL_REPAIR_PASS_PERFORMANCE_FAIL`. TEMA1B closed. No P0/P1 three-seed validation, P2/P3 candidate, 24-run matrix, 200ep, EMA decay search or autoresearch. Do not revive this teacher path by adding another controller.
