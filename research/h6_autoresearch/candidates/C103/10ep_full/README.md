# C103 10ep full export for Brain

- Candidate SHA `af0f3e6c171b0929b9eb5e330b6021d13c405520`; base `3a8ccf5b7d37d74651bc839bbca14c582a8a26d0`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C103-10ep
- Mechanism: Decision-Margin Anchor (DMA; candidate A of manual MR-20261228T182246Z-fe351a; SCC port omitted)
- **Note**: this manual round was bound to `MR-20261228T182246Z-fe351a` (C101 H6-AR-SCC), but Brain's SCC branch was NOT ported; see `PARETO...` predecessor and top-level `SCC_MANUAL_ROUND_C103_C104_BRAIN_REPORT.md`.
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — P0.d_F_last not > 0 (-1.3300); P3.d_F_last not > 0 (-3.1500); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.7084 / A_last +1.3500 / F_last -1.3300; P3 A_inc +1.0117 / A_last +2.1600 / F_last -3.1500
- Coverage: P0 6, P3 12 (requirements 8/10, 16/20)
- Code: `code/C103_code_and_docs.tar.gz`, `code/C103_scientific_only.patch`, `code/C103_vs_base_3a8ccf5b.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/`
- Mechanism aggregation: `mechanism_summary.json`, Inventory: `telemetry_inventory.json`
