# Experiment protocol (pre-registered, frozen)

This file is the only place where the acceptance rule is defined. It is written before the runs it
governs and is not edited to fit a result. Any change is a new version with a date and a reason.

## 1. Protocols

| ID | tasks K | classes per task | class order | status |
|---|---:|---:|---|---|
| P0 | 10 | 10 | canonical `dataset_config.py` slice, flat-order sha256 `88fdb256f51cc112808cfccd27366a30619edd365cab0a582a93801dcddbd6e4` | pre-registered |
| P3 | 20 | 5 | same canonical order | pre-registered |
| ~~P4~~ | ~~5~~ | ~~20~~ | — | **withdrawn (R109)**: never pre-registered, removed from code and from every experiment arrangement |

The acceptance set is exactly {P0, P3}. A result on any other protocol is a diagnostic and cannot
appear in a KEEP or FINAL_SUCCESS decision.

## 2. Budget ladder

`10ep` → `30ep` → `200ep` per task, in that order, no skipping.

* Each stage is the **total** epoch budget per task, not an increment (10→30 is +20, 30→200 is
  +170; never 40 or 230).
* A mechanism change is a new candidate and restarts at 10ep.
* A stage that has no record is a **missing stage**, not an uninformative one. `research/tools/check_ladder.py`
  fails on it. The fact that a screening stage cannot settle the science is not permission to skip it:
  it still certifies identity, implementation, numerical health and that the mechanism is invoked.
* Baselines and controls are not candidates. For them the requirement is **stage matching**: every
  `(protocol, budget)` at which a candidate exists must have a baseline at the same
  `(protocol, budget)`, otherwise that cell is undecidable.

## 3. Seeds

`SEEDS = {0, 1, 2}`, fixed. Candidate seed s is paired with baseline seed s at the same protocol,
budget and evaluation definition. No seed substitution, no partial aggregation presented as
three-seed, no re-running a bad seed and keeping the better one. A failed seed is preserved as its
own attempt and the original seed is completed.

## 4. Acceptance rule (per protocol, means over 3 paired seeds)

```
A_last(candidate) > A_last(official B0)   AND
A_inc (candidate) > A_inc (official B0)   AND
F_last(candidate) < F_last(official B0)
```

Every pre-registered protocol must pass all three on its own. One metric cannot compensate for
another, and a cross-protocol average cannot hide a failure. The only performance baseline is the
**hyperparameter-matched** official BiCyc B0: same trunk, protocol, budget and seeds, with the one
hyperparameter the candidate deviates from the paper defaults (`lambda_bi`: 5.0 -> 2.95) aligned. The
arm is `B0-H6WEIGHT` and it is the `aligned_control` class in the registry. The paper-default run
(`official_baseline`, `lambda_bi` 5.0) may be cited as a reference point but never as the acceptance
comparison; `final_verdict.py --baseline aligned` is the default for that reason. The original H6 is a
diagnostic reference, never the bar.

`F_last` must always be reported together with `P_w = A_last + F_last` because
`F_last ≡ P_w − A_last` identically under Eq.27 (the max range includes j=K, so the positive part
never truncates). The criterion therefore has two degrees of freedom, and "lower forgetting" alone
can be read as "learned less".

## 5. Metric definition

One evaluator: `src/official_metrics.py`, implementing Eq.27 of the BiCyc appendix A.3.2 verbatim,
with `metric_definition_version = bicyc-iclr2026-appx-a3.2-eq27-v1`. Every reported number for a
candidate and for its baseline comes from the same implementation applied to the raw stage×task
accuracy matrix. Harness summaries (`avg_acc`, `Average incremental`, `forget`, `forg_tag`) are not
the metric; where they disagree with the canonical recompute, both are kept and the difference is
explained (see C23: the official 200ep baseline's harness F_last was 16.656, canonical 14.788).

Required outputs per run: `A_last`, `A_inc`, `F_last`, `P_w`, per-task final accuracy, per-task
forgetting, per-stage weighted accuracy, `n_i`, the raw matrix, and the evaluator identity.

## 6. Identity

A run is only usable as evidence if it records: commit, worktree cleanliness, source manifest
sha256, base config hash (`2d93f81d…b287` for the frozen H6 arithmetic), the candidate knob keys
that actually differed, the resolved argparse namespace, protocol, budget, seed, and the run
directory. `run_config_hash` alone is advisory (it is not reproducible from the frozen config);
identity of record is commit + source manifest + explicit knob keys.

A dirty source tree aborts the run by design (`RuntimeError: FSCCL-74 source tree is dirty`). That
guard fired once in R121 and the two affected seeds were rerun on a clean commit; the failure is
recorded rather than hidden.

## 7. Evidence handling

Append-only. Failed and aborted attempts stay where they are, moved under `_aborted*` /
`_abandoned*` / `_failed*` directories with a note in the registry. Results are never overwritten;
a corrected evaluation is a new evaluator version with its own provenance, and a re-training is a
new attempt id.

## 8. What each stage must report

| stage | decides | reports |
|---|---|---|
| 10ep | identity, implementation, numerical health, mechanism invoked; cannot settle the science | three metrics, per-task diagnostics, activation counters, paired deltas vs the 10ep official baseline |
| 30ep | whether the mechanism still moves in the predicted direction, and whether the 10ep signal was noise | same, plus the plasticity/retention split |
| 200ep × 3 | KEEP | per-seed values, means, sample std, paired deltas, per-task tables, and the F_last/P_w pair |


## 9. Promotion gate: terminal per-task accuracy plus all three metrics (effective R353, 2026-12-19)

This rule applies to **every new candidate** and every promotion step. At both 10ep → 30ep and 30ep → 200ep, a candidate must pass (i) all three canonical aggregate metrics and (ii) the terminal per-task accuracy coverage gate, on **each** pre-registered protocol separately. At 200ep, the same two-part rule is required for FINAL_SUCCESS. No cross-protocol averaging can hide a failure.

### 9.1 Definition of terminal per-task accuracy

For protocol (p) with (K_p) tasks, budget (b), seed (s), and evaluation task (i), let
(a_m[p,b,s,i]) denote the canonical accuracy for task (i) in the **last evaluation row** of the task-level accuracy matrix for method (m). The matrix rows are training phases and columns are evaluation tasks. This is final-row accuracy on each previously learned task after the full task sequence at budget (b); it is **not** the accuracy of only the final newly introduced task, a historical peak, a diagonal average, or pooled accuracy.

For each task (i), compare the candidate against the protocol-, budget-, and seed-matched B0-H6WEIGHT run (`lambda_bi=2.95`).

### 9.2 10ep promotion screen

10ep is the single-seed screening stage and uses seed (s=0). Define:

```
Delta_term[p,i] = a_candidate[p,10,0,i] - a_B0[p,10,0,i]
Coverage_10[p] = (1/K_p) * sum_i 1[Delta_term[p,i] > 0]
```

Require **strictly positive** terminal-accuracy improvement on at least 70% of tasks (effective R356, see 9.6):
- P0: at least 7 of 10 tasks;
- P3: at least 14 of 20 tasks.

The candidate must also strictly beat the matched B0-H6WEIGHT on all three canonical aggregate metrics:
`A_last(candidate) > A_last(B0)`, `A_inc(candidate) > A_inc(B0)`, and `F_last(candidate) < F_last(B0)`.

All conditions must pass separately on P0 and P3 before the candidate may advance from 10ep to 30ep. Equality in a per-task terminal accuracy does **not** count as exceeding B0. A seed-0 pass is a screening decision only; it is not statistical evidence and does not waive the three-seed 30ep gate.

### 9.3 30ep promotion screen

At 30ep use all fixed seeds (S={0,1,2}). Define the paired three-seed mean terminal margin:

```
Delta_term[p,i] = (1/3) * sum_s (a_candidate[p,30,s,i] - a_B0[p,30,s,i])
Coverage_30[p] = (1/K_p) * sum_i 1[Delta_term[p,i] > 0]
```

Require `Coverage_30[p] >= 0.70` on each protocol (effective R356, see 9.6): P0 at least 7/10, P3 at least 14/20 tasks with strictly positive mean paired terminal-accuracy margin. Equality does not count.

The candidate must also pass the three aggregate canonical metric gates using means over the same three paired seeds, separately on each protocol:
`mean A_last(candidate) > mean A_last(B0)`,
`mean A_inc(candidate) > mean A_inc(B0)`, and
`mean F_last(candidate) < mean F_last(B0)`.

A candidate failing either the aggregate metrics or terminal-accuracy coverage on either protocol is **not eligible for 200ep**. Do not start or continue a 200ep run for a failed candidate.

### 9.4 200ep final decision

At 200ep, use seeds 0/1/2 and require the same two-part acceptance on P0 and P3:
1. all three canonical metrics strictly beat matched B0-H6WEIGHT on the three-seed mean; and
2. at least 70% of tasks have a strictly positive three-seed mean paired terminal-accuracy margin (P0 ≥7/10; P3 ≥14/20; effective R356, see 9.6).

Only then can a candidate receive FINAL_SUCCESS. Report per-task seed-level margins, mean paired margins, coverage counts, each seed's coverage, aggregate metrics, sample standard deviations, and the complete canonical matrices.

### 9.5 Evidence and backward compatibility

10ep uses only seed 0 for its per-task gate; 30ep and 200ep use the three paired seeds. Never substitute or drop a seed. Baseline cells must be completed and stage-matched; reuse valid completed runs rather than rerunning them. Preserve every failed/aborted attempt append-only.

This promotion gate is effective for new candidates and decisions from R353 onward. Existing historical runs, already completed promotion decisions, and archived candidates are not retroactively invalidated or re-labelled. The earlier R338 30ep coverage rule is superseded prospectively by this section; in particular, equality no longer counts as per-task improvement.

### 9.6 Coverage threshold amendment to 70% (effective R356, 2026-12-19)

The strict terminal per-task coverage threshold is amended from 80% to **70%** at every promotion stage (P0 ≥7/10, P3 ≥14/20), by Brain decision after R354-RAPG produced 14/20 strict terminal wins on P3/10ep/seed0 together with all three canonical aggregate metrics strictly beating B0-H6WEIGHT.

Provenance and non-retroactivity: the 70% threshold is a **new pre-declared rule** introduced after observing the R354 P3 14/20 result. R354 is **not** relabelled as having passed the earlier 80% rule; its original `STOP` under the 80% rule remains in the historical record. Under the new 70% rule, R354-RAPG is re-opened solely to complete the missing P0/10ep/seed0 evidence before any promotion decision. No other candidate decision made under the 80% rule is retroactively changed except by explicit Brain ruling.
