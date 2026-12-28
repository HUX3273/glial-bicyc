# C100 10ep full export for Brain

- Candidate SHA `dba21753357e6c5d1c9dc970b527bfce083a8097`; base `d7f2b93ca2feb7b62e087da5393352b91561f9f3`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C100-10ep
- Mechanism: Moment-Sufficient KD anchor (Bures-Wasserstein vs paired MSE; independent Candidate B)
- Gate (10ep seed0, v3_strict, vs **B0-H6WEIGHT** — NOT Official-B0): **ALGORITHM_GATE_FAILED** — P3.d_A_inc not > 0 (-0.6610); P3.d_A_last not > 0 (-1.4500); P3.d_F_last not > 0 (-2.2500); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.5411 / A_last +1.0200 / F_last +0.9800; P3 A_inc -0.6610 / A_last -1.4500 / F_last -2.2500
- Coverage: P0 6, P3 8 (requirements 8/10, 16/20)
- Code: `code/C100_code_and_docs.tar.gz`, `code/C100_scientific_only.patch`, `code/C100_vs_base_d7f2b93c.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism aggregation: `mechanism_summary.json` (per-batch Pareto conflict/alpha/norm telemetry or MRAA-W2 telemetry, plus `epoch_end.train_acc` trajectory)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- Branch `evidence/PARETO-C099-C100-10ep` also carries Brain's manual request archive and all prior rounds.
