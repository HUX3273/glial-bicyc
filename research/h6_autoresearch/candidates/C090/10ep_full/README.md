# C090 10ep full export for Brain

- Candidate SHA `ad5b29e22730286cdecf4c6f6ba0e282ed52087b`; base `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9`; code branch https://github.com/HUX3273/glial-bicyc/tree/ar/C090-10ep
- Mechanism: SPTR support SNR-preserving transport refit penalty (manual MR-20261228T064421Z-c19005 Candidate B)
- Gate (10ep seed0, v3_strict, vs B0-H6WEIGHT): **ALGORITHM_GATE_FAILED** — coverage P3 seed0 14/20 < 16/20 (80%)
- Vectors: P0 A_inc +0.6819 / A_last +1.7900 / F_last +1.4800; P3 A_inc +0.8685 / A_last +1.5500 / F_last +0.0400
- Coverage: P0 8, P3 14 (requirements 8/10, 16/20)
- Code: `code/C090_code_and_docs.tar.gz`, `code/C090_scientific_only.patch`, `code/C090_vs_base_a0337b1e.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/report.md`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`, `matrices/diag_counts.json`
- Telemetry: `telemetry/P0/seed0/` and `telemetry/P3/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json/config_hash/effective_config/source_manifest/runtime_identity)
- Mechanism telemetry aggregation: `mechanism_summary.json` (per-task `h6_*` events parsed from `diag/apg_s0.jsonl`)
- Inventory: `telemetry_inventory.json` (SHA-256, sizes, JSONL line counts)
- All data live on evidence branch `evidence/RGC-APG-C089-C090-10ep` (based on `evidence/FG-CBW-audit`, so C074/C076/C087/C088/C082 data are on the same branch).
