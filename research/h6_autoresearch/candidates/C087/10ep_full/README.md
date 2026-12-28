# C087 10ep full export for Brain (stage/taskwise comparison vs C076)

- Candidate: **C087 = AR-APG**, SHA `17520ad753080ede99f11604fa6e367a0e6df60c`, branch [`ar/C087-10ep`](https://github.com/HUX3273/glial-bicyc/tree/ar/C087-10ep)
- Parent: C074 (`3e2b536147e670a70c746673df5307fc30363518`); 10ep gate `ALGORITHM_GATE_FAILED` (all six signed deltas > 0; coverage P0 7/10 < 8/10, P3 13/20 < 16/20)
- Code: `code/C087_code_and_docs.tar.gz` (complete code tree: src, tests, fsccl74, tools/autoresearch, research/h6_autoresearch), `code/C087_vs_parent_3e2b5361.patch`, `code/identity.txt`
- Matrices: `matrices/result.json`, `matrices/taskwise_decomposition.json`, `matrices/taskwise_report.md`, `matrices/verify_result.json`
- Runtime telemetry: `telemetry/{P0,P3}/seed0/diag/{apg,pgq,pgq_eval,lebt}_s0.jsonl` plus `env.json`, `run_record.json`, `summary.json`, `identity_audit.json`, `telemetry.json`; SHA-256/lines in `telemetry_inventory.json`
- AR-APG telemetry events in `apg_s0.jsonl`: `h6_c087_arapg` (`c087_installs`, `c087_rank`, `c087_release_on_u`, `c087_ce_energy_u`, `c087_ce_u_atten`, `c087_eig_top`, `c087_eig_min_sel`, `c087_trace_delta`, `c087_grad_norm_ratio`)

## Corresponding C076 data on this same branch
- C076 10ep: `research/h6_autoresearch/candidates/C076/10ep/`
- C076 30ep: `research/h6_autoresearch/candidates/C076/30ep/`
- C076 200ep full-diagnostic (zero-missing telemetry + taskwise report): `research/h6_autoresearch/candidates/C076/200ep_full_diag/`

Definitions: `I` = diagonal acquisition gap, `D` = terminal gap = `I + R`,
`R = P_C - P_B` = relative post-training advantage (NOT recovery, NOT official F_last).
