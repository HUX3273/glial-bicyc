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
- P1 permutation T10/30ep: Δtask0 final = -9.13pp; Δtask0 forgetting = +9.13pp.
- P2 permutation T10/30ep: Δtask0 final = -6.57pp; Δtask0 forgetting = +6.57pp.
- P3 canonical T20/30ep: Δtask0 final = -14.07pp; Δtask0 forgetting = +14.07pp.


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

## Not run / not authorized

- No H6-TCR training has been launched.
- No H6-Generalization 200ep candidate run has been authorized.
- No new ImageNet-100 or CUB-200 run has been launched.
- Historical negative mechanisms (ECAF/ECAFR families, LCCFM/FSCCL controller branches, IUSM independent increment) are not candidate starting points for this line. H6 is the base.
