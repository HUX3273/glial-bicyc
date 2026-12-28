# C093 10ep full export for Brain

- Candidate SHA `a951d35178dbac8d5bd0c2b079936d4b230e1f2d`; base `951d503c81e9c15eb8930eab2e484bed990d809b`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C093-10ep
- Mechanism: DABC (Dominance-Aware Block Clipping; Brain manual MR-20261228T092122Z-794da3 Candidate A)
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P3.d_A_inc not > 0 (-3.1964); P3.d_A_last not > 0 (-2.4300); coverage P0 seed0 1/10 < 8/10 (80%); coverage P3 seed0 6/20 < 16/20 (80%)
- Vectors: P0 A_inc -1.9737 / A_last -2.3200 / F_last +0.3800; P3 A_inc -3.1964 / A_last -2.4300 / F_last +1.2900
- Coverage: P0 1, P3 6 (requirements 8/10, 16/20)
- Code: `code/C093_code_and_docs.tar.gz`, `code/C093_scientific_only.patch`, `code/C093_vs_base_951d503c.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism aggregation: `mechanism_summary.json`
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- Branch `evidence/DABC-C093-C094-10ep` also carries the manual request archive, status report and previous completed manual round (C089/C090).
