# C095 10ep full export for Brain

- Candidate SHA `e8212189134311e53db6343a5d1b9993b510f834`; base `fc93a035577de87e73ad7814a860ec5af2c2dfea`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C095-10ep
- Mechanism: MRAA-CC (class-count cardinality-compensated MRAA, sqrt(C/C0); Brain manual MR-20261228T133132Z-558498 Candidate A)
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — coverage P3 seed0 15/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.7421 / A_last +1.7800 / F_last +1.7300; P3 A_inc +0.9505 / A_last +1.6900 / F_last +0.7000
- Coverage: P0 8, P3 15 (requirements 8/10, 16/20)
- Code: `code/C095_code_and_docs.tar.gz`, `code/C095_scientific_only.patch`, `code/C095_vs_base_fc93a035.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism aggregation: `mechanism_summary.json` (per-task analytical MRAA feature-gradient norm, raw/effective loss, cardinality scale, reference classes)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- Branch `evidence/MRAA-CC-C095-C096-10ep` also carries Brain's manual request archive and all prior rounds.
