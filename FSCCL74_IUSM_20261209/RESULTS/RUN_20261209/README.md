# Six-run non-state evidence mirror

`fsccl74_artifacts.tgz` contains the six formal run directories without `iusm_states/*.pt`.

Each run directory contains:

- `summary.json`
- `runtime_identity.json`
- `source_manifest.json`
- `effective_config.json`
- `requested_config.json` (empty mechanism object; known `apply_policy61` artifact)
- `env.json`
- `run_record.json`
- `iusm_audit.jsonl`
- `diag/apg_s*.jsonl`
- `results/acc_tag-*.txt`

Extract:

```bash
tar -xzf fsccl74_artifacts.tgz
```

The full optimizer state tensors remain at:

`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_10ep/<run>/iusm_states/`

Run IDs:

- `H6-RESET_s{0,1,2}_76a4f5eed7e7_c97379ecb865_fsccl74_10ep`
- `H6-IUSM_s{0,1,2}_76a4f5eed7e7_b5aa234e6b05_fsccl74_10ep`
