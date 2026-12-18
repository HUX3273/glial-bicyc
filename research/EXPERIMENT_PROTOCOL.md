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


## 9. Additional 30ep per-task terminal-accuracy gate (R338, 2026-12-18)

A candidate is eligible to enter 200ep only if it passes both the existing 30ep three-metric gate and this per-task coverage gate on each pre-registered protocol separately.

For protocol p with K_p tasks and seeds S={0,1,2}, let a_cand[p,s,i](K_p) be the canonical terminal accuracy for task i after the final 30ep training stage, and a_B0[p,s,i](K_p) the same task's terminal accuracy from the hyperparameter-matched B0-H6WEIGHT run with the same protocol, 30ep budget and seed. Define:

    Delta_term[p,i] = (1/3) * sum_s (a_cand[p,s,i](K_p) - a_B0[p,s,i](K_p))
    Coverage[p] = (1/K_p) * sum_i 1[Delta_term[p,i] >= 0]

Require Coverage[p] >= 0.80 for each of P0 and P3. Thus P0 requires at least 8/10 tasks and P3 at least 16/20 tasks with candidate terminal accuracy greater than or equal to paired B0. Equality counts as meeting the gate. The comparison is per task at the final 30ep evaluation row, not each task's historical peak, not pooled accuracy, and not a cross-protocol aggregate. Use the same class-count weighting / task accuracy extraction as the canonical evaluator and report the full per-task paired margins, all three seed-level margins, and the count.

This is an additional screen, not a replacement for the existing 30ep metric gate. Passing requires: (i) existing G30: on each protocol, mean over the 3 paired seeds has A_last(candidate)>A_last(B0), A_inc(candidate)>A_inc(B0), F_last(candidate)<F_last(B0), with the existing minimum evidence/identity checks; and (ii) Coverage[p] >=0.80 on both protocols. A candidate failing either condition is NOT eligible for 200ep. Do not start or continue a 200ep run for a failed candidate. Existing historical 200ep results remain historical evidence and are not retroactively invalidated.

The coverage statistic is defined on the three-seed paired mean, not as a requirement that every individual seed independently reach 80%; seed-level counts must nevertheless be shown to expose instability. No seed may be dropped or substituted. This rule is frozen prospectively from R338 onward.
