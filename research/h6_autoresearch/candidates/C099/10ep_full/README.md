# C099 10ep full export for Brain

- Candidate SHA `6a7d402fc6188e788eda54839644c934d500e605`; base `d7f2b93ca2feb7b62e087da5393352b91561f9f3`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C099-10ep
- Mechanism: H6-AR-PARETO Norm-Preserving Pareto Feature Merge (Brain manual MR-20261228T151336Z-aabfdb Candidate A)
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.1960 / A_last +1.5400 / F_last +1.9500; P3 A_inc +0.9119 / A_last +1.9100 / F_last +0.3400
- Coverage: P0 6, P3 15 (requirements 8/10, 16/20)
- Code: `code/C099_code_and_docs.tar.gz`, `code/C099_scientific_only.patch`, `code/C099_vs_base_d7f2b93c.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism aggregation: `mechanism_summary.json` (per-batch Pareto conflict/alpha/norm telemetry or MRAA-W2 telemetry, plus `epoch_end.train_acc` trajectory)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- Branch `evidence/PARETO-C099-C100-10ep` also carries Brain's manual request archive and all prior rounds.
