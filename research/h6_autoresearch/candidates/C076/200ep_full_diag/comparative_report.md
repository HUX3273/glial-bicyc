# C076 200ep full-diagnostic rerun — comparative report

Generated 2026-12-27T18:19:06Z. Diagnostic SHA `aea505e871621d41796ae34b7b3a9eea48af8a4f` (new SHA; read-only full telemetry; NOT official C076 Gate evidence).

Baselines: **B0-H6WEIGHT** (Gate comparator) and **Official-B0** (protocol-matched official baseline), kept distinct.

## Overall (2-seed mean)

- `C076_200ep_full_diag_vs_B0-H6WEIGHT P0`: I -1.270 | P_C -15.375 | P_B -16.590 | R +1.215 | D -0.055 | terminal coverage 7/5
- `C076_200ep_full_diag_vs_B0-H6WEIGHT P3`: I -7.505 | P_C -15.755 | P_B -22.020 | R +6.265 | D -1.240 | terminal coverage 7/9
- `C076_200ep_full_diag_vs_Official-B0 P0`: I +1.540 | P_C -15.375 | P_B -14.700 | R -0.675 | D +0.865 | terminal coverage 7/7
- `C076_200ep_full_diag_vs_Official-B0 P3`: I -3.415 | P_C -15.755 | P_B -18.205 | R +2.450 | D -0.965 | terminal coverage 7/11

Per-task vectors (both seeds, seed mean, sign agreement) in `taskwise_decomposition.json`.

## Telemetry completeness
Full K/P spectra, CE/KD gradient conflict, LEBT/Gaussian/VMMP boundary states, optimizer/LR state and R359 boundary tensors are all captured (see `telemetry_field_inventory.json` and `boundary_tensor_manifest.json`).

