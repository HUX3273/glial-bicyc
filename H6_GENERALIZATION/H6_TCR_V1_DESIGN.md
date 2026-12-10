# H6-TCR v1 — H6-internal protocol adaptation

## 1. Problem statement

H6 is already a strong method on the original CIFAR-100 canonical T10 protocol. The research problem is not to replace it with a new continual-learning architecture. It is to preserve H6's LEBT/APG mechanism while making its existing protection geometry respond correctly to different task organizations.

The available evidence shows a protocol-dependent stability/plasticity trade-off:

| Protocol | Budget | H6 ΔA_last vs B0 | H6 ΔA_inc vs B0 | H6 ΔForget vs B0 |
|---|---:|---:|---:|---:|
| P0 canonical T10 | 200ep | +1.251 | +0.739 | -0.568 (F9) |
| P1 permutation T10 | 30ep | +3.380 | +3.890 | +0.567 (F9) |
| P2 permutation T10 | 30ep | +3.040 | +3.757 | +0.796 (F9) |
| P3 canonical T20 | 30ep | +2.967 | +5.060 | +2.204 (F19) |

P1/P2/P3 also show early-task vulnerability. Task0 final-accuracy deltas are -9.13pp, -6.57pp, and -14.07pp respectively; all 9 paired seed comparisons point in the same direction. In P0, by contrast, H6 task0 final accuracy is +4.27pp over paired B0 seeds 0–2, and task0 forgetting is lower by 4.27pp. Thus the new-protocol phenomenon is not an established defect of H6 on the original P0 protocol.

These protocols differ in task order, task granularity, and/or training budget. They do not isolate one cause. The first candidate therefore targets an internal H6 structure that is demonstrably protocol-bound, without claiming it is already proven to be the cause of all observed losses.

## 2. H6 mechanism surface (frozen baseline)

H6 is the transport-aware combination:

- LEBT: routes the existing bidirectional transport/adaptation paths through the old/new spectral masks (P_A/P_D).
- APG: routes the plastic feature-gradient channel through an activity-geometry operator.
- H6 combines the two as (g_{backbone}=P_{APG}^{T}g_{plastic}+g_{transport}).

The frozen H6 profile is:

- `GLIA_LEBT_START_TASK=5`
- `GLIA_APG_START_TASK=6`
- `GLIA_LEBT_LAMBDA_TASK_SCALES=1.0` for all ten tasks
- `GLIA_LAMBDA_BI=2.95`
- `GLIA_APG_BLEND=0.10`
- `GLIA_APG_OLD_PROJ=0.5`
- `GLIA_APG_OLD_MIX=0.75`
- `GLIA_APG_OLD_K=16`
- `GLIA_APG_FREE_GAIN=0.5`
- `GLIA_APG_REFRESH=10`
- LEBT floors (A/D=0.15), bridge (D=0.55), (K=8), probe (N=512), (	au=0.5)
- IUSM and other FSCCL controllers off.

For P3, the already established H6 phase-20 profile changes only the task-index starts to LEBT=10 and APG=12; the base config hash is `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4`.

## 3. The H6-internal gap

H6's global old-class projector builds one basis from all old class means. The source already contains an optional task-conditioned projector, but its previous implementation hard-coded:

- ten classes per old task (`n_old // 10`);
- reshaping similarity values to `(n_tasks, 10)`;
- an SVD basis built from fixed ten-class slices.

That is a CIFAR-100 T10 assumption. It does not represent the true task boundaries of T20 (five classes/task), TinyImageNet T10/T20 (20/10 classes/task), or CUB-200 T10/T20 (20/10 classes/task). In the frozen H6 profile this branch is disabled, so this hard-coded assumption is not asserted to be the direct cause of the observed H6 failures. It is, however, an existing H6 adaptation surface that must be made protocol-correct before it can be used.

## 4. H6-TCR hypothesis

**Hypothesis:** the same total H6 protection geometry should be allocated across the actual old-task partitions according to how strongly the incoming task overlaps each old task in the stored feature space. A single global old-class basis discards this task-level structure. A fixed ten-class grouping is invalid when task size changes.

For each old task (u), using its actual class range ([s_u,e_u)):

1. Normalize stored old-class means (mu_c) and current-task training-only class means (
u_j).
2. Compute task risk:
   [
   r_u=max_{j,cin[s_u,e_u)} rac{
u_j^	opmu_c}{|
u_j|,|mu_c|}.
   ]
3. Center the old means within each task and compute its leading between-class basis (Q_u), with
   [
   k_u le min(k_{max}, |C_u|-1, S).
   ]
   The (|C_u|-1) bound prevents including the null direction created by centering a small task (especially five-class tasks).
4. Allocate the existing projection strength:
   [
   pi_u=operatorname{softmax}(r_u/	au),qquad
   lambda_u=minleft(1,lambda_0,pi_u,rac{sum_v k_v}{k_u}ight).
   ]
5. Form the bounded operator:
   [
   P_{task}=Pi_{[0,1]}left(I-sum_ulambda_u Q_uQ_u^	opight),
   ]
   where (Pi_{[0,1]}) denotes symmetric eigenspectrum clipping.

When all task ranks are equal, (sum_v k_v/k_u) is exactly the number of old tasks, so the allocation matches the previous mean-one rule. With unequal task sizes, it preserves the total projected-rank budget instead of giving larger tasks a larger budget by construction.

The task-conditioned operator is blended with H6's existing global old-class projector using `GLIA_APG_TASK_MIX`, then combined through the existing `GLIA_APG_OLD_MIX`. All other H6 pathways remain intact.


### Historical duplicate-run check

The optional task-conditioned branch is present in the H6 source with an R1-S6 code comment, but the archived R1-S4 `grid20.json` contains no `GLIA_APG_TASK_PROJ` setting and no task-conditioned projector arm. The inspected R1-S4 report/metrics therefore do not constitute a prior run of H6-TCR. The prior grid tested global old-class projection strength/mix, APG blend, APG end-task, top-k, and free-gain settings. H6-TCR is not a rerun of those arms: it changes the old-class projection from one global basis to true task-partitioned, similarity-weighted bases.

## 5. Leakage and trajectory controls

- Similarity uses only stored old-class means and up to 512 current-task training examples.
- No validation/test examples, test labels, future-task data, or forgetting outcomes enter the operator.
- The probe restores Python, NumPy, CPU Torch, CUDA Torch, and explicit DataLoader generator RNG states after sampling. It restores the model's train/eval mode. This prevents the extra feature probe from changing the paired training shuffle/RNG trajectory.
- No old examples are replayed; no new memory is stored beyond the existing task-level basis/diagnostics.
- The default H6 profile has `GLIA_APG_TASK_PROJ=0`; therefore the new branch is opt-in and does not change H6.

## 6. What is implemented in v1

- `build_task_conditioned_projection` is a pure, testable operator builder.
- Task boundaries are read from BiCyc's `task_offset`, not inferred from a fixed class count.
- Basis rank is capped by classes-per-task minus one.
- Rank-normalized budget preserves the T10 equal-task formula.
- Task projection replaces part of the existing global APG old-class projector; it does not add a new controller or loss.
- Probe restores model mode and RNG states.

## 7. What remains unknown

1. Whether task-conditioned semantic overlap is predictive enough to reduce the P1/P2/P3 retention penalty.
2. Whether task-conditioned projection preserves H6's P0 advantage.
3. Whether the same mapping works on TinyImageNet, ImageNet-100, and CUB-200.
4. Whether the effect persists at the paper's 200ep budget.
5. Whether the current task's 512-example probe is sufficiently representative for datasets with different image resolutions/class counts.

The first executor run is a paired 30ep comparison on P0/P1/P2/P3. It is a learning experiment, not a final generalization claim.
