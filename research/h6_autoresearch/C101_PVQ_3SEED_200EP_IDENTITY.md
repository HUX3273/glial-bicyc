# C101 PVQ 200ep — 3-seed multi-protocol diagnostic (independent of Controller auto research)

## 1. Protocol identity ruling (P2 ≡ P3)

Brain's historic directive defined `P1 = B0_T10`, `P2 = B0_T20`, `P3 = B50_T10` (see
`research/REPO_AUDIT_SNAPSHOT.md` §"Protocol label conflict" and `research/ITERATION_LOG.md` R144).
R144 **withdrew those temporary labels** and locked the existing ledger:

- `P0` = CIFAR-100 cold-start `B0_T10` (10 tasks × 10 classes, canonical order)
- `P3` = CIFAR-100 cold-start `B0_T20` (20 tasks × 5 classes, canonical order)
- `P4` (5 × 20) withdrawn; `P5` (warm-start B50_T10) pre-registered but blocked on runner/dataset/evaluator extensions.

Therefore **Brain's P2 = our P3**: identical 20×5 task allocation, same canonical CIFAR-100 class order,
same runner, same dataset split, same evaluator, same B0-H6WEIGHT baseline. There is no separate
`P2` code path in this repository; running "P2 three seeds" is exactly the P3 seeds {0,1,2} set.
To avoid burning GPU on duplicate cells, the diagnostic adds the genuinely missing **seed 2** on
both P0 and P3; seeds 0/1 are the already archived C101 PVQ 200ep cells.

## 2. Scientific identity of the candidate and seed-2 runner

- Candidate: **C101 PVQ** = `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`
  (`ar/C101-10ep`, pooled-view query readout on H6-AR; parent C074 TTFC).
- Seed-2 cells are produced by a dedicated diagnostic server worktree
  `/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/c101_diag_seed2`
  (branch `diag/c101-pvq-seed2`, HEAD `284d20c`), whose **only** difference from `08d06ee8c598`
  is a diagnostic env-gated seed-2 allowance in `tools/autoresearch/remote_runner.py`
  (`H6_DIAG_ALLOW_SEED2=1`). `source_manifest_sha()` covers only `src`, `fsccl74`,
  `fsccl61/pipeline`, so the scientific source manifest, training argv, dataset/split identity,
  evaluator and B0 reference are byte-identical to seeds 0/1.
- Matched baselines: `tools/autoresearch/reference/b0_200ep.json` already contains
  B0-H6WEIGHT seed 2 for both P0 (`B0H6W_200ep_20261213/..._s2_...`) and P3
  (`ALIGNED200_P3_20261214/..._s2_...`), so all 3 seeds are paired with their own baseline seed.

## 3. Archive layout (filled as cells complete)

- `candidates/C101/200ep_full_3seed/` — combined 3-seed results, per-task D/I/R matrices,
  6 signed deltas × 3 seeds, seed spread, coverage, Tail Advantage, code archive/patch,
  full diag telemetry for all 6 cells, SHA-256 inventory.
- `C101_PVQ_3SEED_200EP_BRAIN_REPORT.md` — final report to Brain.

Remote seed-2 run root: `/data/hxz/fsccl74_h6_autoresearch/ar_runs/284d20c1d266/200ep/{P0_s2,P3_s2}/ (diagnostic runner commit 284d20c1d266; scientific tree identical to 08d06ee8c598)`
(summary `/data/hxz/fsccl74_h6_autoresearch/ar_runs/08d06ee8c598/validate_200ep_seed2.json`).
