# C104 10ep full export for Brain

- Candidate SHA `71740bf94f3d3158ff7cf6966faf8355efded790`; base `3a8ccf5b7d37d74651bc839bbca14c582a8a26d0`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C104-10ep
- Mechanism: Unrouted Anti-Collapse (UAC; candidate B of manual MR-20261228T182246Z-fe351a; SCC port omitted)
- **Note**: this manual round was bound to `MR-20261228T182246Z-fe351a` (C101 H6-AR-SCC), but Brain's SCC branch was NOT ported; see `PARETO...` predecessor and top-level `SCC_MANUAL_ROUND_C103_C104_BRAIN_REPORT.md`.
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — coverage P3 seed0 15/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.7625 / A_last +1.9500 / F_last +1.7800; P3 A_inc +0.9636 / A_last +1.7300 / F_last +0.5000
- Coverage: P0 8, P3 15 (requirements 8/10, 16/20)
- Code: `code/C104_code_and_docs.tar.gz`, `code/C104_scientific_only.patch`, `code/C104_vs_base_3a8ccf5b.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/`
- Mechanism aggregation: `mechanism_summary.json`, Inventory: `telemetry_inventory.json`
