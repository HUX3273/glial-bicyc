# R366 Executor Report — QMC-GC-GBJD (Group-Balanced Joint Decision)

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates
(7/10 terminal coverage, exactly at threshold); P3 failed `F_last` and 70% coverage (13/20,
one task short). Per taskbook, **stop and report**; no tuning, no Stage 2 30ep, no 200ep.

**Candidate identity.** Branch `brain/r366-qmc-gc-group-balanced-jd`, PR #51, exact HEAD
`073d98e55afbe20a0db2d79cdefbcc828fc2868f`, clean worktree. Taskbook states parent
`70e1a2e1`; actual immediate parent is `e0acd1369dc99a6dfd254d6434faba26696185dc`, with
`70e1a2e1` verified as an ancestor (11 R366 commits on top). Historical R363/R364/R365
branches untouched; no shared QMC recursion or Cholesky guard modified.

---

## Stage 0 — code and identity validation

- Focused tests: **5/5 OK**; full suite: **127/127 OK**.
- Config `QMC-GC-GBJD`: `qmc_gaussian_closure`, joint decision ON, group balance ON,
  R362 loss OFF; TAL and cycle fields are **absent** on this R363-based branch (not merely off),
  continuous gate/drift refresh OFF; `lambda_bi=2.95`, margin/probes/RMAR OFF.
- Historical `QMC-GC-JD` remains on the original concatenated per-query CE path:
  `use_qmc_joint_decision_group_balance=False`.
- Loss formula verified numerically: `loss = 0.5*old_group_loss + 0.5*new_group_loss`,
  max abs difference **0.0**; each group averaged internally with equal per-class query
  contribution (8 queries/class in each group).
- Both unrouted and routed adapter paths pass the group-balance flag.
- Gradients finite and confined to adapter; 25% base-priority conflict projection unchanged.
- QMC seed/node identity and variant validation pass; RNG unchanged by loss computation;
  current-task support and Woodbury/dense score parity covered by unit tests.
- Run config hash: `b4393c255e02`.

---

## Stage 1 — 10ep seed0 screen

Runs: P0 `R366_GBJD10_P0_s0` (GPU1, rc=0, 857.5s), P3 `R366_GBJD10_P3_s0` (GPU2, rc=0,
2,015.8s). Baseline: existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 19.17 | 17.53 | PASS (+1.64) |
| P0 | A_inc | 30.660 | 30.094 | PASS (+0.567) |
| P0 | F_last | 9.39 | 10.24 | PASS (−0.85) |
| P0 | terminal positive tasks | **7/10** | — | PASS (≥7, exactly at threshold) |
| P3 | A_last | 8.73 | 7.42 | PASS (+1.31) |
| P3 | A_inc | 21.381 | 20.947 | PASS (+0.434) |
| P3 | F_last | **14.12** | 12.78 | **FAIL (+1.34)** |
| P3 | terminal positive tasks | **13/20** | — | **FAIL (<14)** |

P0 terminal deltas (pp): `[−2.4, −0.1, +1.5, +1.7, +1.6, +3.8, +5.6, +2.7, +3.1, −1.1]`
→ 7/10 positive.
P3 terminal deltas (pp): `[−11.0, −3.4, −2.2, +1.2, +6.8, −0.2, +5.4, +2.8, −0.4, +3.8,
+5.8, +0.2, +5.8, +0.6, −2.6, +4.2, +3.6, −0.6, +5.4, +1.0]` → 13/20 positive.

Relative to R363/R365 10ep (descriptive only): P3 coverage 12/20 → 13/20 and A_last
8.37/8.20 → 8.73, but F_last remains ~14.1 vs B0 12.78; group balancing did not close the
registered P3 gate. P0 coverage 8/10 → 7/10 (still passes).

`P_w` is not emitted by `official_metrics.py`; derived `A_last+F_last` is not an independent gate.

---

## Stop decision

- No tuning of group weights, 25% cap, or other parameters.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r366_forensics/`: `R366_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R366_GBJD10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R366_GBJD10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r366_runs/logs/`.
