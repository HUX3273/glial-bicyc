# C074/C076 30ep telemetry recovery and budget-comparison taskbook

Date: 2026-12-27
Priority: data recovery before next algorithm design
Execution class: **read-only server artifact search/export**
Training: **forbidden**
Code/algorithm changes: **forbidden**
GPU: **none required**

## Objective

Export existing 30ep APG/LEBT/PGQ telemetry for C074 and C076, P0/P3, seed0, and compare it with the already archived C074 200ep telemetry. The purpose is to determine why C074's P3 immediate acquisition is mostly healthy at 30ep but collapses from T12 onward at 200ep.

Do not launch any run. Do not enable new probes or alter the training trajectory. Only recover files that were already written.

## Exact run identities

All four 30ep run roots are authoritative paths from the existing GitHub run manifests:

- C074 P0 s0:
  `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/30ep/P0_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR30ep_3e2b536_P0_s0`
- C074 P3 s0:
  `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/30ep/P3_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR30ep_3e2b536_P3_s0`
- C076 P0 s0:
  `/data/hxz/fsccl74_h6_autoresearch/ar_runs/6cbba1d98c55/30ep/P0_s0/attempt1/H6-RESET_s0_6cbba1d98c55_0d81adeab69c_AR30ep_6cbba1d_P0_s0`
- C076 P3 s0:
  `/data/hxz/fsccl74_h6_autoresearch/ar_runs/6cbba1d98c55/30ep/P3_s0/attempt1/H6-RESET_s0_6cbba1d98c55_0d81adeab69c_AR30ep_6cbba1d_P3_s0`

Identity:
- C074 code SHA `3e2b536147e670a70c746673df5307fc30363518`.
- C076 code SHA `6cbba1d98c55f1ba7178ab6be4ef6823d5005454`, parent C074.
- Both use frozen H6 base hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`.
- Both have stage config SHA-256 `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`.
- Both use seed0 and 30ep.
- Their P0/P3 B0-H6WEIGHT baseline matrices are already archived and should be reused; do not rerun baselines.
- Existing manifests report APG/LEBT/PGQ/PGQ-eval diagnostic counts: C074 P0 958/10/19/55, P3 1918/20/39/210; C076 P0 968/10/19/55, P3 1938/20/39/210.

## Recovery procedure

1. Verify each run root and read `env.json`, `config.json`, run record, source manifest, summary, and any existing diagnostic path declarations.
2. Locate existing APG JSONL, LEBT JSONL, PGQ JSONL, PGQ evaluation JSONL, telemetry summaries, and task-boundary logs. Search only within each exact run root and its explicitly referenced output directories. Do not search unrelated runs as substitutes.
3. Verify the recovered event counts against the archived manifest/diag_counts. If a raw file is absent, record it as missing; do not synthesize it from counts.
4. Preserve raw bytes and compute SHA-256, size, mtime, full source path, event counts, and field inventory. Export a normalized copy only when schema conversion is necessary, with a raw-to-normalized mapping.
5. Reuse the already archived candidate and B0-H6WEIGHT matrices to compute taskwise (I,P_C,P_B,R,D) for C074 and C076 30ep. Do not reconstruct matrices from summaries.
6. Compare C074 30ep with C074 200ep (seed0 matched; seed1 as an additional 200ep replicate), and compare C074 30ep with C076 30ep (same seed, protocol, stage config, and baseline matrix).
7. For APG, summarize per task and seed:
   - (P) eigenvalue min/max/trace/Frobenius norm;
   - CE gradient norm before/after routing;
   - KD gradient norm before/after routing;
   - APG refresh cadence/count;
   - support basis rank, support confidence, P_old weights, free-gain removed fraction;
   - separability loss/exposure gain.
8. For LEBT/PGQ/readout, summarize:
   - old-basis source/rank/entropy and old between/within SNR;
   - (P_A/P_D), routed loss/transport diagnostics;
   - covariance condition/effective rank/operator condition;
   - PGQ state/transport diagnostics and readout recency/margin statistics;
   - C074 TTFC and C076 VMMP event counters, where present.

## Explicitly out of scope

- Do not enable `GLIA_STAGE_A_PATH` or any new diagnostic hook. The current task is recovery of existing data only.
- Do not re-run 30ep, 200ep, or baselines.
- Do not modify code, candidate status, Controller/Worker prompts, or production configuration.
- Do not claim that diagnostic event counts prove the underlying raw files were preserved.

## Required GitHub export

Commit to `autoresearch-evidence` under:

```
research/h6_autoresearch/candidates/
  C074/30ep/telemetry/{P0/seed0/,P3/seed0/}
  C076/30ep/telemetry/{P0/seed0/,P3/seed0/}
  C074_C076_budget_comparison/
    taskwise_30ep_decomposition.json
    budget_comparison.json
    telemetry_comparison.json
    report.md
```

Use actual filenames where available. Do not overwrite existing matrix/metric artifacts.

## Required comparison questions

1. Does C074's APG (P) spectrum differ materially between 30ep and 200ep at matched tasks?
2. Does CE/KD norm balance change with budget, even if (P)'s spectrum remains stable?
3. Does LEBT old-support rank/confidence/SNR change from 30ep to 200ep in the T11→T12 transition?
4. Does C076 VMMP change only the readout/taskwise terminal distribution, or are there accompanying transport-state differences in its telemetry?
5. Which observed changes align temporally with the sharp C074 immediate-acquisition collapse after T11?

Do not answer causality from correlation. Separate observed telemetry changes from hypotheses.

## Deliverables and stop condition

Stop after read-only recovery, comparison, and GitHub commit.

Deliver:
1. evidence branch commit SHA;
2. integrity/event-count table for all four 30ep runs;
3. exact paths and hashes for each recovered raw diagnostic file;
4. taskwise (I,P_C,P_B,R,D) comparisons;
5. per-task APG/LEBT/PGQ summaries for C074/C076 30ep and matched C074 200ep;
6. explicit list of missing raw telemetry.

No training or new algorithm implementation is part of this task.
