# C074 200ep raw-artifact export — read-only Executor taskbook

Date: 2026-12-27
Priority: data recovery before new algorithm implementation
Execution class: **read-only archival/export only**
Training: **forbidden**
Algorithm/code edits: **forbidden**
GPU use: **none required**

## Objective

Recover and archive the existing C074 200ep evidence for P0/P3, seeds 0/1, so Research Brain can complete exact per-task temporal decomposition and design the next H6 candidate from auditable data.

The comparator used by these C074 runs is **B0-H6WEIGHT**, not official B0. Preserve that identity in every file and report. Do not relabel it.

## Known run identity

Candidate C074 code SHA: `3e2b536147e670a70c746673df5307fc30363518`.

Known P3 run roots from the Stage A audit:

- P3 seed 0: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s0`
- P3 seed 1: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s1/attempt1/H6-RESET_s1_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s1`

Locate the corresponding P0 seed0/seed1 run roots from the authoritative validation summary / run registry; do not guess paths.

The Stage A audit recorded P3 candidate summary metrics:
- seed0: A_last 43.16, A_inc 58.1853, F_last 16.63
- seed1: A_last 43.35, A_inc 58.3249, F_last 17.12

## Required procedure

1. Read the authoritative C074 200ep validation summary and each run's `run_record`, `env.json`, `config.json`, `source_manifest`, `summary.json`, and any per-task evaluation/metric artifacts.
2. Locate the exact candidate and B0-H6WEIGHT 10x10 (P0) / 20x20 (P3) accuracy matrices for each seed. Matrix rows must be training stages and columns evaluation tasks. Preserve original files byte-for-byte before any parsing.
3. Locate taskwise immediate diagonal, terminal final-row, and forgetting/peak values if separately logged. Recompute all derived values from the full matrices; never reconstruct a matrix from a summary vector.
4. Identify the exact B0-H6WEIGHT run and config for each paired protocol/seed. Preserve `lambda_bi`, code/source hash, data/task order, evaluator identity, and run config. If any pairing field is absent or mismatched, mark the cell unresolved rather than silently pairing it.
5. Search for existing APG telemetry already produced during these runs: per-task `K)/`P` summaries, eigenvalues/spectrum, refresh counts, CE/KD routed-gradient norms, pre/post-routing gradient direction or cosine, and any saved APG diagnostics. Export only existing telemetry; do not rerun training or recompute model activations.
6. Search for existing LEBT / Gaussian transport task-boundary telemetry: old/new Gaussian means/covariances, transport residuals, routed loss components, old/new support or Fisher summaries. Export only if already present.
7. Record missing artifacts explicitly. In particular, Stage A established that R359/R346 boundary checkpoint tensors were absent; do not claim they exist or try to synthesize them.

## Required archive layout

Create under the current evidence branch:

```
research/h6_autoresearch/candidates/C074/200ep/
  manifest.json
  report.md
  result.json
  per_seed/
    P0/seed0/{candidate_acc_tag_matrix.json,b0_h6weight_acc_tag_matrix.json,metrics.json,run_manifest.json}
    P0/seed1/{...}
    P3/seed0/{...}
    P3/seed1/{...}
  telemetry/
    P0/seed0/...
    P0/seed1/...
    P3/seed0/...
    P3/seed1/...
```

Use actual filenames where source files already exist, but normalize the exported JSON schemas and include a mapping to each original path and SHA-256. Do not fabricate an empty telemetry file; list absence in the manifest.

## Derived taskwise quantities

For each protocol, seed, and task (t), compute from the full paired matrices:

- (I_{s,t}=a^C_{t,t}-a^B_{t,t}) (immediate acquisition gap)
- (P^C_{s,t}=a^C_{K,t}-a^C_{t,t}) (candidate own post-task change)
- (P^B_{s,t}=a^B_{K,t}-a^B_{t,t}) (baseline own post-task change)
- (R_{s,t}=P^C_{s,t}-P^B_{s,t}) (relative post-training advantage)
- (D_{s,t}=a^C_{K,t}-a^B_{K,t}=I_{s,t}+R_{s,t}) (terminal task gap)

Also report, per task:
- both seed values and their mean;
- seed0/seed1 sign agreement;
- candidate and baseline own post-task changes;
- terminal coverage per seed and mean-delta coverage;
- taskwise difference from the best prior checkpoint only if that exact value can be derived from the full matrix.

Do not call (R) “recovery” when (P^Cle0); use “relative post-training advantage.” Keep own accuracy increase (P^C>0) separate.

## Integrity and reporting

- SHA-256 every source artifact and every exported normalized file.
- Record server path, file size, mtime, run identity, code SHA, config hash, data/task-order identity, and baseline identity.
- Recompute A_last, A_inc, F_last from candidate and baseline matrices using the same canonical evaluator; preserve original summary values and explain any discrepancy.
- Fail closed on missing/non-finite/shape-invalid matrices. No imputation.
- The 200ep matrices are diagnostic evidence, not authorization to start another 200ep run.
- Do not change the candidate card's status or any production Worker/Controller configuration.

## Stop condition and deliverable

Stop after read-only recovery, validation, export, and GitHub commit. If any required raw matrix or paired B0-H6WEIGHT artifact is absent, report exactly which file/path is missing and what can still be computed.

Deliver:
1. the commit SHA and branch;
2. a concise integrity table for P0/P3 × seed0/seed1;
3. the four exact source paths and SHA-256s for candidate and paired baseline matrices;
4. the recomputed taskwise decomposition vectors;
5. an inventory of existing APG/LEBT telemetry and missing items.

No training, candidate generation, algorithm edits, or GPU work is part of this taskbook.
