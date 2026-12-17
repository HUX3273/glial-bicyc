# R330 raw offline-analysis evidence

This directory is the evidence handoff for R331 independent offline re-analysis. It contains the scripts and per-task numerical outputs from R330; it does not contain new training, new candidate definitions, or a parameter update.

## Provenance

- Server root: `/data/hxz/fsccl74_h6_autoresearch` (run directories remain there).
- Instrumented replay branch: `executor/r330-tals-instrumentation` @ `e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e`.
- Executor report branch: `executor/h6-autoresearch` @ `5e0def1b0e1db2ab74fb47a85d265abbe6028d3a`.
- Brain taskbook: `brain/r330-latent-state-instrumentation` @ `009f5c36ee4a2a35145a9b104ffdcdf7cc9894a0`.
- R331 taskbook: `brain/r331-offline-state-mining` @ `77e3160befa9cc39c9e8851354c878dd3c281f28`.

`MANIFEST.json` records the exact 18 runs, protocol/arm/seed mapping, run identities, SHA256 of every probe JSON, and SHA256 plus completeness for all 270 task-boundary bundle manifests.

## Directory contents

- `MANIFEST.json` — run identity, seed/protocol mapping, file hashes and server paths.
- `probes/*.json` — 18 per-run files (P0/P3 × B0-H6WEIGHT/C016/C017 × seeds 0/1/2). Each file has one entry per eligible task (P0 5–9; P3 5–19) with CE/D gradient geometry, `G_t`, Fisher overlaps (continuous + rank sweep), `D_g`/`A_g` Jacobian spectra, transport support error and Gaussian mean/covariance errors.
- `bundle_manifests/` — 270 `manifest.json` files, one per task boundary, each with SHA256 and byte size for the 14 saved artifacts in that bundle. The bundles themselves (`model_state`, `old_model_state`, `criterion_state`, distiller/adapter states, task-local transport adapter, pre/post Gaussian state, `covs_inverted`, router operators, fixed probe tensors, loss flags) remain on the server at the `tals_dump_dir`/`run_root` paths in `MANIFEST.json`.
- `scripts/` — exact analysis and launch scripts used for R330 Stage 0–2 and the offline probes.
- `verification/` — canonical-metric identity checks against the original R325/R327/R328 runs and the aggregated diagnostic tables.

## Identity and integrity

- R330 replayed 18 × 30ep cells: six Stage-1 seed-0 cells and twelve automatic seed-1/2 cells. Every replayed matrix matched its registered original with max cellwise difference `0.0000 pp` and every official metric difference `0.0000 pp`.
- All 270 task-boundary bundles are marked `complete=true`; no missing file or failed SHA256.
- Seed 0 uses the `s0b` run roots (the first `s0` attempt was stopped before completion after a recorder defect was found; those failed directories remain on the server but are not part of this evidence set).
- The recorder was opt-in via `GLIA_TALS_DUMP_DIR`; unset it is a strict no-op. All offline analysis is zero-update: no optimizer step, no parameter change, no test-driven adaptation.

## Reproduction

On the server, for one run (example):

```bash
cd /data/hxz/fsccl74_h6_autoresearch/repo_r330_v3
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
/home/hxz/miniconda3/envs/jittor_env/bin/python \
  /tmp/r330_probe_one.py \
  /data/hxz/fsccl74_h6_autoresearch/runs/R330_H6_C017_P0_s0b P0 C017 0 OUT.json
```

`scripts/r330_aggregate.py` runs all 18 cells and produces the aggregated channel trajectories. Per-task values are already in `probes/`; `scripts/r330_onset.py` and `scripts/r330_ranksweep.py` reproduce the onset and projector-rank summaries quoted in the R330 iteration log.

## Analysis caveats (also recorded per task in probe JSON `notes`)

- The 32×64 probe covariance is singular; the AC gradient uses a 1e-3 jitter.
- `g_D` is computed from the exact routed new→old/old→new MSE terms and effective `lambda_bi`; cycle/engram scalar terms were not reconstructible from saved artifacts and are not included.
- Bures distance is omitted because empirical old-class covariances are rank deficient.
- `F_post` (post-transport current readout) and `F_pull` (old readout pulled back by the actual `D_g` Jacobian) are separate measurements in separate coordinate systems and must not be mixed.

No new training is authorized by this handoff.
