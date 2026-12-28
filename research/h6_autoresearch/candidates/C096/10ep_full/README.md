# C096 10ep full export for Brain

- Candidate SHA `33bb31f15a9aa3e07a30e3204c59f443d1f16f37`; base `fc93a035577de87e73ad7814a860ec5af2c2dfea`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C096-10ep
- Mechanism: MRAA fixed-unit ablation control (multiplier=1.0 with paired counterfactual gradient telemetry; Candidate B)
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — coverage P3 seed0 15/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.7561 / A_last +1.8600 / F_last +1.7500; P3 A_inc +0.9407 / A_last +1.5800 / F_last +0.5900
- Coverage: P0 8, P3 15 (requirements 8/10, 16/20)
- Code: `code/C096_code_and_docs.tar.gz`, `code/C096_scientific_only.patch`, `code/C096_vs_base_fc93a035.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism aggregation: `mechanism_summary.json` (per-task analytical MRAA feature-gradient norm, raw/effective loss, cardinality scale, reference classes)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- Branch `evidence/MRAA-CC-C095-C096-10ep` also carries Brain's manual request archive and all prior rounds.
