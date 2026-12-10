# Executor bundle contents and usage

The curated archive is produced by `tools/build_h6_executor_bundle.py` and published by the GitHub Actions workflow `.github/workflows/build-h6-executor-bundle.yml`.

## Included

- Full `src/` tree needed to execute H6, BiCyc, the dataset pipeline, and APG/LEBT.
- `FSCCL76/`: protocol JSONs, runner, metric/audit code, Stage2R-R1 report and machine-readable audit.
- `fsccl61/pipeline/`: run reservation, identity, and selector utilities used by the runner.
- `H6_GENERALIZATION/`: research design, full BiCyc protocol lock, H6 ledger, candidate profile, executor taskbook, and autoresearch plan.
- Focused H6 and policy tests, server shims, environment profiles, and the ZIP builder itself.
- The essential prior LEBT/APG and BTAPG research protocols/results plus root-level decision and experiment records.

## Deliberately omitted

- Datasets, pretrained weights, checkpoints, and GPU-specific environment binaries. These must be mounted or installed by the executor.
- Raw historical training logs and redundant run dumps. The selected aggregate metrics, source manifests, Stage2R-R1 raw audit JSON, reports, and experiment ledger are included.
- Closed mechanism implementation trees not imported by the H6 runner. Their conclusions remain summarized in the decision/evidence records.

## Reproducible identity

The ZIP is self-contained: it includes a minimal clean Git repository, so `git rev-parse`, `git ls-files`, and `git hash-object` work from the extracted root. `BUNDLE_MANIFEST.json` and `UPSTREAM_COMMIT.txt` record the exact upstream source commit, included paths, byte counts, and SHA256 for every source file. The local snapshot commit differs from the upstream commit but preserves every included file byte-for-byte. The builder refuses to package a dirty upstream worktree.

## Executor entrypoint

1. Read `H6_GENERALIZATION/README.md`.
2. Read `H6_GENERALIZATION/EXPERIMENT_LEDGER.md` and `PAPER_PROTOCOL_LOCK.md`.
3. Follow `H6_GENERALIZATION/EXECUTOR_TASKBOOK.md` exactly.
4. Do not start the 20-round autoresearch loop until the taskbook's first H6-TCR validation has been reviewed by Brain.
