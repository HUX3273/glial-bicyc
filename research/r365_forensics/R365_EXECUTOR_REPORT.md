# R365 Executor Report — QMC-GC-JDTAL (R363 + TAL, no cycle)

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates (8/10
coverage); P3 failed `F_last` and 70% coverage (12/20). Per the standing gate, **stop and
report**; no tuning, no Stage 2 30ep, no 200ep.

**Candidate construction.** Per Brain ruling (R364 cycle withdrawn), R365 was built by the
Executor from the fixed R363 baseline `executor/r363-stage0-fix` HEAD `70e1a2e1`, porting only
TAL temporal-adjusted negative supervision from R364 and excluding the unstable adapter-refit
cycle. Branch `executor/r365-qmc-gc-jd-tal`, HEAD `9d0255a080bb41495132a254ff86625ed441140e`.
R364 history untouched; shared `safe_cholesky_pgq` untouched.

---

## Stage 0 — code and identity validation

- Targeted tests: **10/10 OK**; full suite: **132/132 OK**.
- Config `QMC-GC-JDTAL`: `qmc_gaussian_closure`, joint decision ON, TAL ON, R362 loss OFF,
  continuous gate/drift refresh OFF; `lambda_bi=2.95`, margin/probes/RMAR OFF.
- R363 `QMC-GC-JD` config unchanged (joint decision ON, TAL OFF).
- TAL checks: Q state expands across tasks without resetting seen classes; Q update reads only
  real minibatch labels (synthetic QMC query labels ignored); balanced fixed point finite;
  old-class negative weight decays while new-class weight grows.
- Cycle explicitly absent: no `use_qmc_adapter_cycle` flag, no `_qmc_cycle_loss`, no `D_g`
  parameter in joint loss; real stream labels wired into both unrouted and routed adapter
  paths; 25% conflict projection retained.
- Run config hash: `603a1e20b363`.

---

## Stage 1 — 10ep seed0 screen

Runs: P0 `R365_TAL10_P0_s0` (GPU1, rc=0, 892.9s), P3 `R365_TAL10_P3_s0` (GPU2, rc=0,
1,824.9s). Baseline: existing R351 B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 19.16 | 17.53 | PASS (+1.63) |
| P0 | A_inc | 30.653 | 30.094 | PASS (+0.559) |
| P0 | F_last | 9.18 | 10.24 | PASS (−1.06) |
| P0 | terminal positive tasks | **8/10** | — | PASS (≥7) |
| P3 | A_last | 8.20 | 7.42 | PASS (+0.78) |
| P3 | A_inc | 21.016 | 20.947 | PASS (+0.069) |
| P3 | F_last | **14.16** | 12.78 | **FAIL (+1.38)** |
| P3 | terminal positive tasks | **12/20** | — | **FAIL (<14)** |

P0 terminal deltas (pp): `[−2.4, +0.5, +1.7, +2.2, +1.1, +4.4, +5.3, +2.3, +2.3, −1.1]`
→ 8/10 positive, with Task 6 +4.4 and Task 9 +2.3.
P3 terminal deltas (pp): `[−10.4, −3.0, −2.4, +2.2, +5.2, −2.8, +4.0, +3.8, −5.4, +1.2,
−1.0, +0.6, +7.8, +0.6, −1.6, +6.6, +5.2, −1.8, +5.6, +1.2]` → 12/20 positive.

Relative to R363 10ep (descriptive only): P0 A_last 18.96→19.16, F_last 9.23→9.18, coverage
8/10 unchanged; P3 A_last 8.37→8.20, F_last 14.08→14.16, coverage 12/20 unchanged. TAL did
not close the registered P3 gap in this screen.

`P_w` is not emitted by `official_metrics.py`; it is the derived `A_last+F_last` and is not an
independent gate.

---

## Stop decision

- No tuning in place; no shared QMC recursion change; no cycle reintroduced.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r365_forensics/`: `R365_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R365_TAL10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R365_TAL10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r365_runs/logs/`.
