# C101 (PVQ) 200ep full export for Brain

- Candidate SHA `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`; base `4ec168c2c4ebd968e782191fa9a85cae0dc082bf`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C101-10ep
- Mechanism: PVQ — eval-only pooled-view query readout (score the L2-normalised pooled raw two-view query feature once with unchanged stored prototypes/precisions); parent C074 (TTFC).
- Manual promotion: user authorized `manual_promotion_skip_30ep_gate` after 30ep `ALGORITHM_GATE_FAILED`; 10ep `STAGE_PASSED` and 30ep evidence preserved.
- Gate (200ep, seeds 0/1, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED**; reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)
- 2-seed mean signed deltas: P0 d_A_inc +1.0538 / d_A_last +0.2150 / d_F_last +0.9700; P3 d_A_inc +0.3424 / d_A_last +0.2050 / d_F_last +4.7650
- Per-seed terminal coverage: P0 [6,6]/10; P3 [9,10]/20 (requirements 8/10, 16/20)
- Code: `code/C101_code_and_docs.tar.gz`, `code/C101_scientific_only.patch`, `code/C101_vs_base_4ec168c2.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0`, `telemetry/P0/seed1`, `telemetry/P3/seed0`, `telemetry/P3/seed1`; inventory `telemetry_inventory.json`
