# C089 10ep full export for Brain

- Candidate SHA `909cf745dcc33c2a9a4084f6e9296bb8431f8923`; base `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C089-10ep
- Mechanism: RGC-APG-version-bound (Brain design port; manual MR-20261228T064421Z-c19005 Candidate A)
- Gate (10ep seed0, v3_strict, vs B0-H6WEIGHT): **ALGORITHM_GATE_FAILED** — coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.7349 / A_last +1.7500 / F_last +1.6900; P3 A_inc +0.8893 / A_last +1.6000 / F_last +0.3700
- Coverage: P0 7, P3 15 (requirements 8/10, 16/20)
- Code: `code/C089_code_and_docs.tar.gz`, `code/C089_scientific_only.patch`, `code/C089_vs_base_a0337b1e.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/report.md`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`, `matrices/diag_counts.json`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism telemetry aggregation: `mechanism_summary.json` (per-task `h6_*` events parsed from `diag/apg_s0.jsonl`)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- All data live on evidence branch `evidence/RGC-APG-C089-C090-10ep` (based on `evidence/FG-CBW-audit`, so C074/C076/C087/C088/C082 data are on the same branch).
