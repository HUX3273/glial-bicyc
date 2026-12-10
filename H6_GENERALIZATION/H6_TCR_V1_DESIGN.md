# H6-TCR v1 — H6-internal protocol adaptation

## 1. Research question

H6 is the fixed performance base. It already exceeds official BiCyc on the original CIFAR-100 canonical T10 protocol across A_last, A_inc and forgetting. The failure to solve is protocol sensitivity: under class-order permutations and T20, H6 retains higher aggregate accuracy but its old-task forgetting becomes worse than B0.

The goal is not to add a second learner, controller, replay mechanism or loss. It is to modify the way H6's existing APG old-class protection geometry is allocated so the same H6 operator remains appropriate when task boundaries, task count and class order change.

## 2. What the evidence says

| Protocol | Budget | H6 ΔA_last vs B0 | H6 ΔA_inc vs B0 | H6 ΔF_old vs B0 |
|---|---:|---:|---:|---:|
| P0 canonical CIFAR T10 | 200ep | +1.251 | +0.739 | -0.568 (F9) |
| P1 permutation CIFAR T10 | 30ep | +3.380 | +3.890 | +0.567 (F9) |
| P2 permutation CIFAR T10 | 30ep | +3.040 | +3.757 | +0.796 (F9) |
| P3 canonical CIFAR T20 | 30ep | +2.967 | +5.060 | +2.204 (F19) |

P1/P2/P3 task-0 final-accuracy deltas are -9.13pp, -6.57pp and -14.07pp. P0 canonical T10/200ep task-0 final accuracy is +4.27pp over paired B0 seeds 0–2. Thus early-task loss is not an established property of H6 on its original protocol; it emerges under changed task protocols/budgets.

The comparisons are not a fully crossed design: P0 is 200ep while P1/P2/P3 are 30ep. We therefore do not attribute the entire effect to task count or order alone. The first candidate targets a concrete H6 implementation limitation while the protocol matrix is expanded.

## 3. Frozen H6 mechanism — no redesign

H6 is the existing BiCyc + LEBT + APG composition:

- LEBT routes its existing bidirectional transport/adaptation paths through old/new spectral masks P_A/P_D.
- APG routes the plastic feature-gradient channel through its activity-geometry operator.
- H6 combines them at the feature gradient as:
  g_backbone = P_APG^T * g_plastic + g_transport.

The frozen H6 profile remains unchanged:
- LEBT starts at task 5; APG starts at task 6 for T10.
- P3 uses the already registered phase-20 profile: LEBT starts at task 10 and APG at task 12.
- LEBT task scales remain all 1.0.
- APG blend=0.10; global old projection=0.5; old mix=0.75; old rank=16.
- lambda_bi=2.95; IUSM and other FSCCL controllers remain off.

The official `src/approach/bicyc.py` is not modified. H6 baseline runs retain task-conditioned projection disabled.

## 4. Specific H6 adaptation surface

The existing APG implementation already contains an optional task-conditioned old-class projector, but its previous grouping assumed exactly ten classes per task:
- old class count divided by ten;
- similarity reshaped to (number_of_tasks, 10);
- SVD bases built from fixed ten-class slices.

That assumption is wrong for T20 (five classes/task), TinyImageNet/CUB T10 (20 classes/task), and TinyImageNet/CUB T20 (10 classes/task). In the frozen H6 profile this branch is disabled, so this is not claimed as the proven cause of H6's observed forgetting penalty. It is an existing H6 operator that must become protocol-correct before it can be used for adaptation.

## 5. H6-TCR hypothesis and operator

**Hypothesis:** the global H6 old-class projector compresses all old tasks into one subspace. A protocol-adaptive version should retain H6's same projection budget but distribute it across the actual old-task subspaces according to the current task's semantic overlap with those old tasks.

At task t:
1. Read exact old-task boundaries from BiCyc's task_offset. Do not infer ten classes/task.
2. Obtain current-task class means from at most 512 current-task training examples, using the existing model representation. No validation/test examples or labels are read.
3. For each old task u, center its stored class means and compute a leading between-class basis Q_u. Rank is capped by min(k_max, classes_in_task-1, feature_dim).
4. Compute task risk r_u as the maximum cosine similarity between a current-task class mean and any stored class mean belonging to old task u.
5. Allocate a fixed total rank-weighted projection budget:
   weight_u = softmax(r_u / temperature)
   lambda_u = clip(base * weight_u * (sum_v rank_v) / rank_u, 0, 1)
6. Form P_task = clip_spectrum(I - sum_u lambda_u * Q_u Q_u^T, [0,1]).
7. Blend P_task into H6's existing global old-class projector. H6's LEBT path, APG activity operator, losses, optimizer and training schedule are otherwise unchanged.

For equal task ranks, lambda_u reduces to base * number_of_old_tasks * weight_u, exactly matching the previous mean-one allocation. For unequal task sizes, multiplying by total_rank/rank_u preserves the total projected-rank budget before clipping. **Known v1 limitation:** risk_u currently uses a max over old-task class means. That max can have a class-count effect when task sizes are unequal; the first validation matrix uses balanced tasks, and the eight BiCyc paper cells are balanced. Do not claim unbalanced-task generality until a normalized log-mean-exp or fixed-top-k risk aggregator is tested as a later H6-internal refinement.

This is an allocation change inside H6's APG operator, not a new controller or loss. It introduces no exemplar replay, additional trainable network, or test-time information.

## 6. Implementation and safeguards

- Pure function: `build_task_conditioned_projection`.
- True task offsets come from BiCyc's `task_offset`.
- The centered-basis rank cap prevents null directions for five-class tasks.
- The 512-example probe is training-only. Python, NumPy, CPU Torch, CUDA Torch and explicit DataLoader generator RNG states are restored; model train/eval flags are restored.
- Candidate profile is opt-in and separately SHA256-identified by the runner.
- Default H6 has task projection off; no H6 baseline identity or official BiCyc source is changed.
- Existing H6 task projection knobs are the only candidate search surface: K, temperature, task/global blend, and task projection strength.

## 7. What this experiment can establish

The first paired CIFAR matrix tests whether task-conditioned reallocation can reduce the observed forgetting penalty while preserving H6's accuracy advantage. It cannot establish 200ep convergence or cross-dataset generality.

The next development steps must remain within H6:
- If TCR helps, search only its four existing APG allocation settings.
- If it partly helps, inspect the per-task risk/basis allocation and make one targeted change to this same H6 operator.
- If it does not help, do not add a new module family. Re-examine which existing H6 operator/parameter is mis-scaled by task granularity or representation drift, then design the next H6-internal modification.

No universal-generalization claim is made until all eight BiCyc paper benchmark cells are tested under the locked protocol and the same method beats H6 and official BiCyc on all three paper metrics.
