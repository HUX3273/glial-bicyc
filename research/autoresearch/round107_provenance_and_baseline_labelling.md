# R107 — Provenance and baseline labelling of the P4 protocol, and an operational error corrected

Three audit questions, answered from the repository and the run directories rather than from
memory.

## 1. P4 is my own diagnostic — it is not in the task book

The task book pre-registers **two** protocols: T10 (10 tasks × 10 classes) and T20 (20 tasks ×
5 classes). It never mentions a five-task protocol.

P4 was added by me in commit **`8086265`**, and the code says so in place:

```python
# P4 is a DIAGNOSTIC protocol, not a pre-registered acceptance protocol. It exists
# to falsify the protected-fraction law: with K = 5 and the frozen onset at index 5,
# the transport is never activated, so H6 must degenerate exactly into the
# weight-only arm. If it does not, the law is wrong.
"P4": {"num_tasks": 5, "nc_first_task": 20, "apg_stage": "AR5",
       "desc": "CIFAR-100 T=5, 20 classes/task (diagnostic: onset index never fires)"},
```

Two consequences that must appear wherever its numbers appear:

1. **The FINAL_SUCCESS claim covers the two pre-registered protocols (P0, P3).** P4 is
   supplementary mechanism evidence, and calling the set "three protocols" without the label
   was imprecise on my part.
2. **P4's "official baseline" is my own launch of the official code at K = 5**, not a
   published protocol setting. It is protocol-matched and budget-matched in the operational
   sense (same code, same hyper-parameters, same canonical class order, same evaluator), but
   CIFAR-100 T=5×20 is not one of BiCyc's reported settings, so it carries less external
   authority than the T10/T20 baselines.

If P4 is to count as an acceptance protocol, it has to be pre-registered by the Research Brain
and its three-seed baseline completed (s0 and s1 are in flight / done, s2 launched).

## 2. Which baseline the three-metric scorecard used

**Official B0** in every scorecard row I have presented. That is the task book's rule: the
unique performance baseline is the protocol-matched, budget-matched official BiCyc. The
hyperparameter-aligned control (`B0-H6WEIGHT`) exists only for attribution, not acceptance.

But because the distinction changes the answer, here is the same candidate against all three
baselines at once (P0, 200ep, seeds 0/1/2, all from raw matrices):

| arm | A_last | A_inc | F_last | P_w |
|---|---:|---:|---:|---:|
| official BiCyc B0 | 51.883 | 64.491 | 14.913 | 66.797 |
| aligned control (λ_bi 2.95, no LEBT/APG) | 52.787 | 65.808 | 16.833 | 69.620 |
| original H6 (frozen onset) | 53.317 | 66.026 | 14.290 | 67.607 |
| **candidate (onset at 20 class engrams)** | **53.147** | **65.655** | **12.263** | 65.410 |

| candidate − baseline | A_last | A_inc | F_last |
|---|---:|---:|---:|
| **− official B0** (acceptance) | **+1.263** 3/3, sig (1.72× MDE) | **+1.164** 3/3, sig (2.00×) | **−2.650** 3/3, sig (2.08×) |
| − aligned control | +0.360 3/3, **not sig** (0.43×) | **−0.153** 1/3, not sig | −4.570 3/3, sig |
| − original H6 | −0.170 1/3, not sig | **−0.371** 0/3, **sig (worse)** | −2.027 3/3, sig |

So the honest wording, and the one I will use from here:

> Against the acceptance baseline (official BiCyc) the candidate is significantly better on all
> three metrics. Against a hyperparameter-aligned control it is better **only on forgetting**
> (A_last is +0.36 and not resolvable, A_inc is −0.15 and not resolvable). Against the original
> H6 it trades a significant −0.37 pp of incremental accuracy for a significant −2.03 pp of
> forgetting — which the task book explicitly permits, since the original H6 is a diagnostic
> reference and not a threshold.

## 3. An operational error, recorded

While pre-empting a baseline run I used `pkill -f "tag B0P4"`. The GPU 7 queue process carried
that string in its own argument list, so the **queue** was killed while its child kept running.
Result: the P4 official baseline for seed 0 was never launched and the queue log shows a START
with no END.

Corrected: `B0P4` seeds 0 and 2 relaunched on GPUs 7 and 1; the gap is visible in the log and is
recorded here rather than smoothed over. Rule adopted: kill by PID, never by a pattern that can
appear in a launcher's own arguments.

## 4. Live status

| run set | state |
|---|---|
| P0 candidate (rule-20) | **complete**, 3 seeds, all three significant vs official |
| P3 candidate (rule-20) | launched, 3 seeds, 200ep |
| P3 frozen | complete (passes all three means; F significant) |
| P4 candidate (rule-20) | 2 of 3 seeds complete: 60.00/70.21/7.05 and 59.37/70.40/7.88 |
| P4 official baseline | seed 1 running, seeds 0 and 2 relaunched |
