# H6 Autoresearch — Base Foundation Audit

NOTE (2026-12-22): seed policy amended — all budgets use seeds {0,1} only; see `SEED_POLICY_AMENDMENT_20261222.md`. Statements below about 3-seed gates describe the 2026-12-21 state and are superseded.

Historical note: superseded by the 2026-12-22 2-seed amendment and the reliability repair (v2 staged gates). Kept as the original foundation audit record.

Status: Executor audit completed 2026-12-21 on branch `executor/h6-continuous`
(created from Brain PR #63 head `3b9f0a90e9acd5fca0b45a95dccb5cefc99d73a8`,
whose base is `78a9e8a8374080c6f380366c542b96d9804cea68` = `executor/h6-autoresearch`
at FAMe falsification). This document records the exact source identities, the
reconstructed clean foundation, the protocol/B0 contract, and every discrepancy
found while auditing. Machine-readable companions: `source_manifest.json`,
`evidence_ledger.json`.

## 1. Brain handoff and repository state

* PR #63 (Draft, unmerged) adds exactly two documentation files on top of the
  Executor branch: `research/H6_AUTORESEARCH_FOUNDATION.md` (`7012869d4bfe…`)
  and `executor/H6_AUTORESEARCH_FOUNDATION_HANDOFF.md` (`3b9f0a90e9ac…`).
  It contains no code. The handoff is an authorization, not a started run.
* Before this audit a stale foreground `codex-autoresearch` run (schema 2,
  run id `9595fc8b…`, goal "audit rounds 43–50", 3 iterations) was still
  `active` with Git drift (expected HEAD `87926ed…`, actual `78a9e8a…`). It
  was archived via the skill's own `archive` command to
  `autoresearch-results/archive/20261221-125715/`. No run was active at the
  time the new lifecycle started.
* Working branch for this work: `executor/h6-continuous`. Candidate
  development runs create their own branches `ar/Cxxx-10ep` from a recorded
  parent commit; the checkout is never shared with another worker.

## 2. Protocol audit — a material discrepancy with the task book

The task book asks for "P0, P1, P2, P3" and "12 protocol–metric acceptance
conditions". The repository defines **two** registered protocols:

| ID | Tasks | Classes/task | Definition |
|---|---:|---:|---|
| P0 | 10 | 10 | canonical CIFAR-100 T10 slice |
| P3 | 20 | 5 | canonical CIFAR-100 T20 slice, same class order |

Evidence:
* `research/EXPERIMENT_PROTOCOL.md` §1: acceptance set is exactly {P0, P3};
  P4 (T5) was withdrawn as never pre-registered.
* `fsccl74/run_h6_reset.py` `PROTOCOLS` contains only P0 and P3.
* `research/ITERATION_LOG.md` (~line 657) and `research/REPO_AUDIT_SNAPSHOT.md`:
  an earlier Brain directive temporarily used labels P1=B0_T10, P2=B0_T20,
  P3=B50_T10; the **R144 ruling withdrew those labels and locked protocol
  IDs to the existing ledger**. There is no permuted P1/P2 protocol in this
  repository.

Decision: **do not invent P1/P2.** Verify/validation/lifecycle measure the
registered set {P0, P3} = 6 protocol–metric cells per budget. If Brain later
registers new protocols, that is a new protocol version requiring a real
definition and matched B0 cells, not a silent relabel. `tools/autoresearch/
stage_config.json` records this and the code refuses unknown protocols.

## 3. Historical asset audit (exact identities)

All commits resolved from the local clone (PR refs fetched from origin).
Stage-1 values are 10ep seed 0, Δ = candidate − B0-H6WEIGHT unless noted.

| Round | Brain ref | Executor / code ref | What it is | Key evidence | Verdict |
|---|---|---|---|---|---|
| R344 | `brain/r344-qmc-gc-deterministic-transport` `d27b452` | — | QMC-GC Gaussian state closure (`quadrature_state_mode=qmc_gaussian_closure`) | 30ep×3 per foundation doc: P0 (+0.233,+0.158,−0.137), P3 (+1.727,+0.823,−0.373) | reusable state base, not sufficient alone |
| R358 | `brain/r358-h6-boundary-dynamics` `e11cae2` | diagnostics only | Boundary-dynamics forensics | 30ep P0 9 boundaries×255=2295 A-steps vs P3 19×120=2280; transport ops 450 vs 950; APG routed batches 2040 vs 3360; current-task fit residual small while old-support displacement larger | measured protocol difference, **not causal proof** |
| R367 | `brain/r367-qmc-gc-c019-fusion` `e0387b2` | `992b433` | QMC-GC + C019 (APG identity) | P0 (+1.710,+0.525,+1.360) cov 9/10 PASS; P3 (+0.970,+0.714,−0.800) cov 14/20, F fails | negative (P3 F) |
| **R368** | `brain/r368-qmc-gc-c003-discriminative-routing` `9d34e79` | `executor/r368-synced` `0d67e56`; server manifest `07fabd1457bd…` (51 files) | **clean QMC-GC + C003 + native APG ON** (`QMC-GC-C003`) | P0 18.86/30.466/8.95 → (+1.330,+0.372,+1.290) cov 8/10 PASS; P3 8.84/21.803/13.01 → (+1.420,+0.856,−0.230) cov 12/20 fail | **selected foundation** |
| R369 | `brain/r369-qmc-gc-c003-c019-triple-fusion` `aa3aec3` (PR #54) | `5ab6d89` | QMC-GC + C003 + C019 | P0 (+1.380,+0.430,+1.300) cov 7/10 PASS; P3 (+1.570,+0.879,−0.140) cov 14/20, F fails | APG-off ablation only |
| R370 | `brain/r370-qmc-gc-c003-odgp-handoff` `412debe` (PR #55) | `9db462a` (identity failure), `5a788f1` (fixed HEAD) | QMC-GC + C003 + ODGP | P0 (+1.360,+0.390,+1.450) cov 8/10 PASS; P3 (+1.320,+0.777,−0.230) cov 14/20, F fails | negative/neutral |
| R371 | (R371 branch) | `executor/r371-qmc-gc-c003-sgcp` `91e770d` | QMC-GC + C003 + SGCP | 10ep P0 (+1.400,+0.390,+1.430) 8/10; P3 (+1.290,+0.733,−0.060) 14/20 F fails. **200ep×3**: P0 A_last −1.247±0.418, A_inc −0.199±0.014, F_last −1.130±0.513 (cov 4/2/5); P3 A_last −0.220±0.599, A_inc −0.767±0.142, F_last −5.367±0.613 (cov 10/11/9) | **decisive negative**: F gap compression only, accuracy loss |
| R372 | `brain/r372-qmc-gc-c003-sbgcp` `2b82329` (PR #56) | `7da3b27` | QMC-GC + C003 + SBGCP | P0 (+1.430,+0.405,+1.480) 8/10 PASS; P3 (+1.200,+0.790,−0.410) 13/20 fail | negative |
| R374 | `brain/r374-apg-route-causal-control` `2c410eb` (PR #58) | same | 3-arm APG causal control A/B/C | 30ep×3 mean deltas (A native APG): P0 (−0.083,+0.131,+0.400) cov 4/4/5; P3 (+1.123,+0.508,−0.107) cov 12/13/12. Stage3 200ep user-cancelled | arms undifferentiated at 30ep |
| R376 | `brain/r376-…` `a96bfcb` (PR #60) | `executor/r376-stage0-fix` `ad13737` | QMC-GC + C016 + RMT + LBMT | 10ep weak pass; 30ep×3: P0 A_last −1.100, A_inc −0.033, F +2.807 cov 4/6/6; P3 A_last −2.280, A_inc −1.549, F +2.987 cov 8/10/8 | negative |

### PR #58 ancestry (do not infer identity from PR title)

`git log` on PR #58 head `2c410eb` shows its parent is `91e770d`
(`executor/r371-qmc-gc-c003-sgcp`) and its merge-base with the main executor
line is `ee35f1da`. The PR therefore **includes the R371 SGCP code path**
(`SplitGradientConflictProtection`, SGCP dispatch in `bicyc_lebt_apg.py` /
`bicyc_apg.py`, `use_sgcp` field) and changed two R368 fail-closed guards in
`lebt_controller.py` from `QMC-GC-C003` to `QMC-GC-C003-C019` only. Its arm A
(`QMC-GC-C003-APG`) is the intended clean control only because
`use_sgcp=False`; the code tree is not the clean R368 tree. R374 Stage 1 cells
were explicitly reused from R368's `QMC-GC-C003` runs, which confirms that
the clean source identity is the R368 branch, not PR #58.

## 4. Reconstructed clean foundation

Applied on top of PR #63 head: the exact versions of the R368 source files
that implement the composition, from `origin/executor/r368-synced` `0d67e56`:

* `src/approach/glia61/config.py` (+10 lines: `QMC-GC-C003` entry + id)
* `src/approach/lebt_controller.py` (+9: fail-closed C003 basis for the variant)
* `src/approach/pgq_state.py` (+6: variant→mode map)
* `fsccl74/run_h6_reset.py` (+4: seed injection and diag allowlists)
* `tests/test_h6_invariant_ops.py` (+30: variant tests)

Then a single stable candidate entry was registered for the autonomous run:

* variant name **`H6-AR`**, bit-identical in configuration to `QMC-GC-C003`:
  `use_continuous_gate=False, use_drift_refresh=False, spectral_basis_mode=
  "efm_grad", use_adaptive_rank=True, min_rank=2, max_rank=12,
  use_soft_spectral_mask=True, quadrature_state_mode="qmc_gaussian_closure"`;
  native H6 APG stays ON (`disable_apg_routing` default False, no `use_sgcp`),
  `lambda_bi=2.95`, frozen base hash `2d93f81d…b287`.
* `H6-AR` is wired into the same five dispatch points (config, pgq mode map,
  runner seed/diag allowlists, lebt_controller fail-closed check) and covered
  by `tests/test_h6_ar_foundation.py`.
* No SGCP/ODGP/SBGCP/C019 code path is enabled; no FAMe code is involved.

Why not base on PR #58 and delete SGCP? The handoff allows either direction;
the R368 tree is the smaller, already-tested clean source (and is the actual
source identity of the verified 10ep cells). R368 `QMC-GC-C003` is therefore
the foundation; PR #58 arm A's functional equivalence is noted, not assumed.

## 5. Official B0 reference cells

Pinned matrices under `tools/autoresearch/reference/b0_{10ep,30ep,200ep}.json`
were extracted from the server `b0_summary.json` files of the verified runs:

* 10ep s0: `SCREEN10_20261213/B0-H6WEIGHT-P{0,3}_s0_*`
* 30ep s0–2: `BASELINE30_MATCHED_20261215` (P0), `BASELINE30_MATCHED_P3_20261215` (P3)
* 200ep s0–2: `B0H6W_200ep_20261213` (P0), `ALIGNED200_P3_20261214` (P3)

Every stored matrix was recomputed locally with the repository's
`src/official_metrics.py` (`bicyc-iclr2026-appx-a3.2-eq27-v1`) and agrees with
the recorded `A_last/A_inc/F_last` to < 1e-6. No baseline was rerun.

## 6. Verify / Guard / Lifecycle contract

* **Verify** (`tools/autoresearch/h6_verify.py --stage 10ep`): real 10ep
  screen, seed 0, P0+P3, variant `H6-AR`, on the GPU server (`remote_runner.py`
  syncs a clean worktree from a pushed commit, schedules P0/P3 in parallel on
  free 2080 Ti cards, reuses completed cells idempotently). Recomputes
  canonical metrics from raw matrices, compares with matched B0, emits
  `search_score` = mean of the 6 signed deltas as the last stdout line JSON.
  Artifacts: `autoresearch-lifecycle/verify/<sha>/result.json`.
* **Guard** (`tools/autoresearch/h6_guard.py --stage 10ep`): identity pins,
  mutable-scope check, forbidden-pattern scan on the diff, per-run frozen-base
  hash / `H6-AR` runtime variant / QMC+LEBT+APG diagnostics active, canonical
  recompute consistency, and the full CPU unit-test suite on the server worktree.
  Low performance is a normal discard, not a guard failure.
* **Lifecycle** (`tools/autoresearch/lifecycle.py`): outer candidate controller
  with persistent state in git-ignored `autoresearch-lifecycle/state.json`.
  Candidate Cxxx: 10ep `codex-autoresearch` background run (promotion when any
  finished trial passes frozen §9.2) → 30ep validation (P0/P3 × seeds 0,1,2,
  §9.3) → 200ep validation (§9.4) → ACCEPTED or failure analysis + next
  candidate. Only the 200ep 6-cell gate ends the research. There is no fixed
  iteration/candidate cap. Stage validation is cell-idempotent, so a killed
  controller resumes without repeating completed runs.

## 7. Discrepancies / decisions ledger

1. **P1/P2 do not exist** (see §2). Measured cells = 6, not 12.
2. The task book's soft promotion language conflicts with the frozen
   pre-registered §9.2/9.3 gate. Automated promotion uses the frozen gate
   (all three metrics strictly > B0 and terminal coverage ≥70% on both P0/P3);
   the 10ep stage remains exploratory across iterations within a candidate,
   and failure of a candidate never stops the outer research loop.
3. 200ep runs cost hours per cell on shared 2080 Ti cards (10ep: P0 ≈14.5 min,
   P3 ≈34 min measured on R368 cells). The controller queues cells as cards
   free and never changes the acceptance standard for speed.
4. GPU0 is excluded for 30ep/200ep (known flaky for long jobs) and only used as
   a fallback for 10ep when no other card is idle.
