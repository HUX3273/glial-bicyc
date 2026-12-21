# R376 — QMC-GC-C016-RMT-LBMT: long-horizon balanced readout-margin transport

**Branch:** `brain/r376-qmc-gc-lbmt-readout-margin-balance`  
**Base:** R375 branch `brain/r375-qmc-gc-c016-radial-moment-transport`  
**Candidate ID:** `QMC-GC-C016-RMT-LBMT`  
**Status:** Brain source implementation/taskbook prepared; no tests or training run by Brain.  
**Purpose:** Address long-horizon task-wise degradation by preserving old-class decision margins under the exact official Mahalanobis readout, while penalizing class-concentrated transport error.

## 1. Research hypothesis and evidence boundary

Historical long-budget runs show that aggregate accuracy/forgetting can conceal a split task-wise outcome: a subset of tasks improves while another subset degrades. Prior candidates establish several relevant constraints:

- C022's angle-only freedom helped acquisition but harmed retention: removing radial/coordinate anchoring alone is unsafe.
- C018's predictive-Fisher metric did not retain its short-budget accuracy gains at 200ep.
- C020/C021 posterior-KL transport did not recover the coordinate anchor's performance; R376 must not repeat posterior KL under a new name.
- R340 showed multi-hop Gaussian closure divergence, but reducing that divergence alone did not establish terminal accuracy gains.
- R374 found APG route choice was not the dominant short/medium-budget bottleneck.
- R375's QMC-GC + C016 + RMT is an unvalidated source candidate; R376 inherits it, but this PR does not claim R375 or LBMT works.

These observations motivate, but do not prove, the hypothesis that long-horizon task imbalance is partly caused by cumulative distortion of old-class decision margins that is not visible to global feature MSE, global radial moments, or prototype pairwise Euclidean distances.

Quantitative anchors retained from the historical result ledger:

| Historical result | Protocol/budget | Delta A_last | Delta A_inc | Delta F_last | Interpretation |
|---|---|---:|---:|---:|---|
| C019 | P0, 200ep | -0.077pp | -0.070pp | -1.853pp | Forgetting improves while both accuracy metrics decline. |
| C019 | P3, 200ep | -0.387pp | -0.454pp | -3.697pp | Same retention/acquisition tradeoff, stronger on T20. |
| C004 | P0, 200ep | +0.720pp | +0.109pp | -2.910pp | A long-budget gain is possible, but cross-protocol generalization was not established. |
| R353 | P3, 10ep | 12/20 tasks above control; task deltas -4.0 to +10.4pp | Aggregate metrics improved | — | Task-level nonuniformity is visible before long training. |
| R344 | P0/P3, 30ep | 6/10 and 16/20 tasks above control | Aggregate gains +0.233pp and +1.727pp in A_last | — | Task-level balance differs by protocol and candidate. |

The C019 identity also follows the canonical metric decomposition: an F_last improvement can coexist with lower A_last when the best historical peak (P_w) has fallen. It is therefore unsafe to interpret a lower F_last alone as better long-horizon retention. These numbers are evidence of the performance pattern, not evidence that margin drift caused it.

## 2. Why the previous LBMT sketch was revised

Training has no old-image replay. Therefore it cannot compute empirical old-task margin distributions. R376 uses only old-class sufficient statistics already available before each new task: `means`, `covs_inverted`, and the exact normalized/unnormalized Mahalanobis score convention. It does not fabricate old samples or claim that prototype margins equal empirical task accuracy.

The repository already contains TCTC prototype geometry: it preserves globally normalized pairwise Euclidean distances among old means after A mapping. R376 is not another Euclidean prototype-distance loss. It protects the old readout's class-vs-competitor margins after the existing A→D transport cycle.

## 3. Mathematical objective

For old class (i), stored prototype (mu_i), and official readout score

[
s_j(x)=-\frac12(x-\mu_j)^TQ_j(x-\mu_j),
\]

with the exact readout's optional L2 normalization applied to (x) and (mu_j), select the (K=\min(4,C-1)) strongest old-readout competitors (N_i) at the frozen prototype (mu_i). Selection is detached and fixed for the current task.

Teacher margin:
[
m^0_{ij}=s_i(\mu_i)-s_j(\mu_i),\quad j\in N_i.
]

The live transport cycle is (F=D_g\circ A_g), using the actual routed H6 adapters. Student margin:
[
m^1_{ij}=s_i(F(\mu_i))-s_j(F(\mu_i)).
]

Normalize each class's margin error by its own frozen margin RMS:
[
e_{ij}=\frac{m^1_{ij}-m^0_{ij}}
{\sqrt{K^{-1}\sum_{j\in N_i}(m^0_{ij})^2}+\epsilon}.
]

Per-class distortion:
[
\ell_i=K^{-1}\sum_{j\in N_i}\operatorname{SmoothL1}(e_{ij},0).
]

Balanced risk:
[
L_{LBMT}=\mathbb E_i[\ell_i]+\operatorname{Var}_i(\ell_i).
]

The mean term prevents uniformly large damage from hiding; the variance term penalizes concentration of damage in only a subset of old classes. This is class-balanced, not task-index-conditioned. It uses no task IDs, task position, schedule, future data, or old samples.

Dose matching uses detached EMAs to express (L_{LBMT}) in the running scalar units of RMT's D-anchor. The combined D objective is:
[
L_D^{R376}=\frac12\left(L_{RMT}
+\operatorname{DoseMatch}(L_{LBMT};L_{RMT})\right).
]
Thus the aggregate D-anchor scalar scale remains comparable to R375; the change is the additional readout-margin gradient, not a free increase in D-loss weight.

## 4. Mechanistic rationale and limits

- **Readout alignment:** protects actual Mahalanobis score differences rather than Euclidean prototype distances or saturated posterior probabilities.
- **Boundary focus:** nearest competitors target the local decision boundaries most likely to flip; four competitors cap compute and avoid all-pairs cost.
- **Class balance:** mean + variance prevents both global degradation and concentration of error in a subset of classes.
- **H6-native:** gradients flow through the existing (A_g) and (D_g) maps; all teacher statistics and competitor identities are detached.
- **No replay:** only stored means and official precision matrices are used.
- **No task-index logic:** the objective treats all old classes symmetrically.

Limitations: prototype margins are a deterministic proxy, not empirical old-task margins. The A→D cycle is an adapter transport constraint, not a direct measurement of the current backbone's old-image accuracy. A positive LBMT telemetry signal does not prove causal explanation; only task-wise accuracy trajectories can test whether it reduces long-horizon split outcomes.

## 5. Implementation scope

R376 retains R375's QMC-GC, C016 predictive-Fisher basis, RMT D-anchor, native APG, LEBT A/D masks, cycle/pair losses, optimizer, schedule, official readout and evaluator. It adds only:
1. frozen old-class nearest-competitor margin references at task build;
2. live readout-margin preservation on (D_g(A_g(\mu_i)));
3. class-wise mean+variance risk and detached dose matching;
4. activation/finite/gradient telemetry and unit tests.

No posterior KL, new trainable module, replay, controller, task-index schedule, coefficient sweep, or evaluator modification.

## 6. Executor taskbook

### Stage 0 — implementation validity (no training)
1. Verify exact branch/head and candidate identity `QMC-GC-C016-RMT-LBMT`.
2. Run:
   ```bash
   python -m py_compile src/approach/h6_margin_transport.py src/approach/lebt_controller.py src/approach/bicyc_lebt.py src/approach/glia61/config.py src/approach/pgq_state.py fsccl74/run_h6_reset.py
   PYTHONPATH=src python -m unittest tests.test_h6_margin_transport tests.test_h6_readout_moment tests.test_h6_invariant_ops -v
   PYTHONPATH=src python -m unittest discover -s tests -v
   ```
3. Verify candidate config: QMC-GC, C016 predictive Fisher, adaptive rank 2–12/soft mask, RMT on, LBMT on, native APG on, SGCP off.
4. Run the zero-epoch identity probe (adapt `--gpu` and `--run-root` to the Executor's available device/storage):
   `python fsccl74/run_h6_reset.py --arm H6-RESET --seed 0 --gpu 1 --protocol P0 --nepochs 0 --h6-variant QMC-GC-C016-RMT-LBMT --run-root <unique-r376-stage0-root>`
   Confirm variant, run seed, `lambda_bi=2.95`, QMC identity and output artifacts. This verifies runner identity only; it does not claim the LBMT path was exercised.
5. Stage 1's first eligible incremental-task batch must verify that frozen references cover all old classes, every class has (K=\min(4,C-1)) competitors, `lbmt_active=true`, and margin loss/dose/dispersion are finite. Confirm task-local diagnostics reset correctly.
6. Verify gradients reach both existing adapter maps through (D_g(A_g(\mu))); no gradient reaches means, precision matrices, or competitor selection. Confirm no replay/image access and no change to evaluator/readout.
7. Check RMT and LBMT scalar dose telemetry: the combined D-anchor should remain on the RMT reference scale; persistent non-finite or cap-saturated scaling is a stop condition.

Stage 0 failure stops; no training.

### Stage 1 — short no-collapse screen
Run P0 seed0 and P3 seed0 at 10ep/task. Reuse exact matched B0-H6WEIGHT and R375 control baselines if identities match; do not rerun B0 or R375 unnecessarily. Continue if implementation is live/finite and neither protocol has both (Delta A_{last}<-2pp) and (Delta A_{inc}<-2pp). Record task coverage and margin diagnostics, but do not demand early F_last sign.

### Stage 2 — primary candidate screen
If Stage 1 is healthy, run P0/P3 × seeds 0/1/2 at 30ep/task. Reuse exact matched baselines. Report canonical `A_last`, `A_inc`, `F_last`, (P_w), paired seed deltas, P0 coverage threshold 8/10, P3 16/20, every task's terminal delta, per-task diagonal/terminal trajectory, and:
[
\Delta F_{last}=\Delta P_w-\Delta A_{last}.
]
Also report LBMT class-loss mean/std/max and dose scales by task, without treating telemetry as performance evidence.

No 200ep is required or authorized by this taskbook. Do not run coefficient sweeps or ablations. Return all results and exact source identity to Brain.

## 7. Falsification and decision

The mechanism is not supported if:
- LBMT is active/finite but task-level negative tail and coverage do not improve versus matched R375/H6 controls;
- accuracy gains are obtained only by worsening (F_{last});
- one protocol benefits while the other suffers material acquisition/retention collapse;
- margin loss is dominated by a few classes or dose scaling saturates persistently.

Advance only if aggregate metrics and task-level negative-tail/coverage improve without violating the canonical three-metric contract. Causal ablations are deferred until a promising candidate exists.
