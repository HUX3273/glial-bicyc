# FSCCL-73 Gate 0 — PDFEM Historical Functional Event Information

## 0. Scope and authorization

This is an **offline counterfactual replay of existing Stage A-2 200-epoch H6
checkpoints**. It does not launch training, does not modify H6 or the official
BiCyc algorithm, does not merge the draft PR, and does not implement a
controller. The only new code under test is the isolated PDFEM primitive and a
reporting harness around it.

Repository: `HUX3273/glial-bicyc`
Branch: `fsccl73-functional-consequence-memory`
Branch HEAD: `1aa49989b5936f7d07f7fe199a303dc19ef9903c`
Requested base main: `c239e6868ad814153c47a521d37e4a43dce6d167`
Server actual `main`: `53690863bd75840426ae0506affe2eb88fc5f991`
`c239...` is an ancestor of HEAD; the branch diff against both refs is the same
three new files / 281 lines. The actual server `main` is recorded rather than
rewritten.
Draft PR: `#21`

## 1. Question

FSCCL-71 showed that predicted old-task damage can preserve ranking while failing
to calibrate magnitude. FSCCL-72 showed that transplanting old BN buffers and
old classifier geometry into the current network does not restore old function.
Gate 0 asks a narrower question that must be answered before any controller:

> Can a state key and an update-response key from the same checkpoint interval
> retrieve the intervals that actually harmed **both** old and current function,
> better than state-only, action-only, shuffled-event, and base-rate controls?

This is an information-retrieval question, not a causal single-step control
claim. Each event is the cumulative effect of a real checkpoint-to-checkpoint
training interval.

## 2. Event definition

For seed `s`, task `j` (1..9), and interval `a -> b` in
`{5->10, 10->20, 20->50, 50->100, 100->200}`:

\[
E_e=(z_e,a_e,s_e^{old},s_e^{new})
\]

- `z_e`: `normalize(mean_x f_{θ_b}(x))` on the **current task's official
  validation split**, using the before checkpoint and its BN buffers.
- `a_e`: `normalize(mean_x [f_{θ_a}(x)-f_{θ_b}(x)])` on the same split. This is a
  functional response direction, not a parameter-space gradient.
- `s_e^{old}`: sign of the equal-old-task-weight change in closed-set signed
  margin over all previously learned tasks, measured on each old task's own
  validation split and own class set.
- `s_e^{new}`: sign of the closed-set signed-margin change on the current task's
  own validation split.
- An event enters the memory only when both labels are `-1` (Pareto-dominated:
  old harmed and new not improved). A trade-off with old `-1` and new `+1` is
  explicitly not treated as a harmful event.
- Event memory stores the two 64-D keys and two signs only. No image, sample,
  activation array, gradient, checkpoint, or damage magnitude is stored.

The maximum event count is `3 seeds × 9 old-task-bearing tasks × 5 intervals =
135`. `task0` has no old task and creates no old-function event. Missing or
invalid checkpoints are recorded, never synthesized.

### 2.1 Old-function outcome

For each old task `i`, use the checkpoint-native `means` and `covs_inverted`
slice for that task's class set, the same official validation transform, and the
same closed-set signed-margin definition used by Stage A-2. The old-task change
is the arithmetic mean over old tasks (equal task weight), not over images or
classes. Each old task's before/after margin and delta remain in the audit table.

### 2.2 Current-function outcome — declared reconstruction

A Stage A-2 `task{j}_epoch{k}` checkpoint's native `means` contain only classes
seen through task `j-1`; they do not contain task `j`'s own classes. Therefore
the current-task readout cannot be read from the checkpoint. For this Gate 0
diagnostic only, the current task's 10-class closed-set readout is reconstructed
for both before and after models from the current task **train** split using the
official `create_distributions` recipe:

- original image plus horizontal flip;
- `torch.cov` over the 2N class features;
- `shrink_cov(cov, 3)`;
- `norm_cov`;
- matrix inverse.

Validation is used only to compute the margin; it is never used to fit class
means or covariances. This is an **offline diagnostic readout**, not a
checkpoint-native readout. The report labels it as such. All old-task margins
use the checkpoint-native readout.

### 2.3 Label uncertainty

For every before/after pair, a deterministic sample-level bootstrap is run with
`B=1000`, 95% percentile interval, and a pre-registered seed derived from
`seed, task, interval, old_task`. Resampling is within each task's validation
split; old-task intervals are bootstrapped independently and then averaged with
equal task weight.

- CI entirely above 0: `+1`.
- CI entirely below 0: `-1`.
- CI crossing 0: `uncertain` (`0`), retained in `EVENTS_ALL.csv` and
  `EVENT_LABEL_AUDIT.csv`, excluded from Gate metrics.
- No threshold is adjusted after seeing labels.
- `|a_e| <= 1e-8` is `action_invalid`; it is not force-normalized and is not a
  valid event.

## 3. Retrieval rule (pre-registered)

The deployed PDFEM primitive uses:

- `state_temperature = 0.15`
- `action_power = 2.0`
- `min_state_similarity = 0.5`
- capacity `256`

For a query `(z,a)` and memory event `(z_e,a_e)`:

\[
c_z=\langle z,z_e\rangle,\quad c_a=\max(0,\langle a,a_e\rangle)
\]

\[
u=\operatorname{clip}\left(\frac{c_z-0.5}{0.5},0,1\right)
\]

\[
\ell_e=\frac{c_z}{0.15}+2\log(c_a+\epsilon)
\]

An event is eligible iff `u > 0` and `c_a > 0`. PDFEM applies a softmax over
eligible events and predicts each sign by the weighted vote of the memory signs.
If no event is eligible, or the total weight is zero, the query falls back to the
training-fold sign majority. No top-k cutoff is applied in the primary PDFEM
arm; the operator uses all eligible dominated events.

**This rule was fixed before labels were inspected.** The Gate does not tune
temperature, power, threshold, top-k, or bootstrap count on results.

## 4. Controls and folds

Primary folds: leave-one-seed-out (`seed0`, `seed1`, `seed2`). Training memory is
built only from the other seeds; the held-out seed is queried only. Diagnostic
folds: leave-one-task-out (`task1`..`task9`), with no event from the held-out
task in memory.

Controls:

1. `base_rate` / no-memory: training-fold sign majority.
2. `state_only`: same softmax, state confidence only.
3. `action_only`: same softmax, action cosine only.
4. `pdfem`: state + action.
5. `state_shuffled`: permute training state keys across events; labels and
   actions stay attached to their original events.
6. `action_shuffled`: permute training action keys across events.
7. `random_event`: 10 random training events with equal weights.

No random train/test split is used anywhere. Adjacent epochs of the same task
cannot leak across a held-out task fold, and the same seed cannot leak across a
held-out seed fold.

## 5. Metrics

- old-sign balanced accuracy and new-sign balanced accuracy.
- dominated-event balanced accuracy (binary dominated vs not dominated).
- dominated-event precision, recall, test base rate.
- dominated-event coverage:
  - `coverage_all`: fraction of all test events whose eligible memory contains a
    dominated training event;
  - `coverage_dom`: fraction of **true dominated test events** with such a
    retrieval. Gate uses `coverage_dom`.
- per-seed and per-task metrics.
- memory bytes, size, dominated count.
- operator trace, min/max eigenvalue, eligible count, match confidence, identity
  fraction (from the actual `ParetoFunctionalEventMemory.operator`).
- paired bootstrap for PDFEM vs the strongest shuffled control, resampling test
  events within each held-out seed.

## 6. Pre-registered Gate 0C

All conditions must hold on the three leave-one-seed-out folds:

1. PDFEM dominated balanced accuracy is higher than **every** shuffled-event
   control (`state_shuffled`, `action_shuffled`, `random_event`) in all 3 seeds.
2. The gain over the strongest shuffled control is **at least 10 percentage
   points** in all 3 seeds.
3. The paired bootstrap 95% CI lower bound of the gain is **> 0** in all 3 seeds.
4. PDFEM dominated precision is above the test dominated base rate in all 3
   seeds.
5. PDFEM `coverage_dom` is **at least 20%** in all 3 seeds.
6. PDFEM dominated balanced accuracy is above both `state_only` and
   `action_only` in all 3 seeds.
7. Results are not supported by one task or one seed alone: at least 6/9
   leave-one-task-out folds and at least 2/3 leave-one-seed-out folds must show
   positive PDFEM-vs-strongest-shuffle dominated balanced accuracy; per-task and
   per-seed tables are reported.
8. At least 30 valid events and at least 10 dominated events exist overall; each
   held-out seed test fold must contain both dominated and non-dominated valid
   events.

If validity/coverage is insufficient, the result is **INCONCLUSIVE**, not
lowered-threshold PASS. If any condition fails, the result is **FAIL** and
Gate 1 is not authorized.

## 7. Known identity caveats

The branch is based on `c239...`, while the FSCCL-71/72 worktree used
`bc34...`. Four of the five H6 source files match FSCCL-71/72:

- `bicyc.py`: `55d7744e...`
- `resnet18.py`: `798de50f...`
- `data_loader.py`: `60263fd8...`
- `dataset_config.py`: `bbde4200...`

`bicyc_apg.py` in the branch is `4682c5d1...`, versus the FSCCL-71/72 identity
`4819ec59...`; the 131-line difference is the Stage A probe patch present in
`bc34` but absent from the `c239`-based branch. It is not PDFEM code and is not
used by this offline evaluator. The evaluator uses the frozen FSCCL-68/71
`resnet18.py`, official data transform, and checkpoint-native readout. This is
recorded as an explicit identity exception in `RUNTIME_IDENTITY.json`; it is not
reported as a five-file match.

## 8. Stop / next step

This Gate authorizes no training, no H6 modification, no PR merge, no controller,
and no BN/statistics sweep. A PASS only authorizes designing Gate 1
(identity/random matched-rank/PDFEM/shuffled-event causal operators). A FAIL or
INCONCLUSIVE retains all evidence and returns the route to Brain for hypothesis
re-evaluation.


