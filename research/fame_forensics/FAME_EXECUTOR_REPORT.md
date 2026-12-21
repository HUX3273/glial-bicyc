# FAMe Executor Report — Synthetic Mechanism Falsification

**Status:** `STAGE 0/1/2/3 COMPLETE; STAGE 4 (CIFAR-100 / Tiny-ImageNet) NOT STARTED`.
FAMe was implemented independently of BiCyc/H6 and tested only on synthetic streams as
authorized. The synthetic evidence does **not** support advancing FAMe to benchmark
training: certified curvature bounds cause plasticity collapse, first-order-only variants
lose the true-margin guarantee and do not beat matched-memory OGD/SketchOGD/QGPM, and the
sparse residual at practical `k` collapses the feasible update cone.

## 1. Identity and Stage 0 audit

- Brain FAMe branch/PR #62: `brain/functional-margin-facet-memory` at
  `096d872` (docs `research/FAME_ALGORITHM_PROPOSAL.md`, `research/FAME_PRIOR_ART_AUDIT.md`,
  `executor/FAME_EXECUTOR_HANDOFF.md`). Brain branch was not modified.
- Executor implementation on `executor/h6-autoresearch`:
  `1e82b8b462b435378cb8caecc22258448ced323b` (implementation/test commit `7f96eaa` plus
  active-set selector ablation commit `1e82b8b`). Clean server worktree
  `/data/hxz/fsccl74_h6_autoresearch/repo_fame` at this commit.
- Source manifest: `53b5e1cd738dc5ea788f30827ed9eb1d790d78e2d85c0c9d6e27267316b8e143`
  (13 files: `fame/*.py`, `tests/test_fame_*.py`, `research/fame_forensics/*.py`).
- Environment: Python 3.10.20, NumPy 1.26.4, PyTorch 1.12.1+cu102, CPU execution; CUDA
  available on server but unused. Facets use fp16 sparse values and fp32 scalars; tests
  use float64 models where high-precision references are needed.
- Isolation: `fame/` imports only stdlib/numpy/scipy/torch (and optional local `cvxpy`
  import inside `solve_projection_cvxpy`); AST audit found **no** BiCyc/H6 imports
  (`approach`, `datasets`, `fsccl61`, `fsccl74`, `bicyc*`, `lebt_controller`, etc.).
- Margin observable: `m_tau = z_y - tau*logsumexp_{c!=y}(z_c/tau)`, default `tau=1.0`,
  fixed known label universe `C` from initialization (unseen-class logits included), only
  post-update examples with `m_tau >= 0` are eligible for acquisition.
- Full audit: `outputs/stage0_audit.json`.

## 2. Stage 1 — implementation summary

Implemented in `fame/`:

- `margin.py`: numerically stable smooth margin; per-example autograd gradient; global
  top-`k` absolute-value sparsification with deterministic tie-breaking and fp16 values;
  residual `eps_i = ||a_i - Q16(TopK_k(a_i))||_2` computed against the final stored sparse
  vector (includes quantization error); affine intercept `b_i = m_i - a~_i^T theta_i`.
  `Facet` has `__slots__ = (idx, val, b, eps, d, kappa)` only.
- `solver.py`: convex projection
  `min_u 0.5||u-u0||^2 s.t. lower_i(theta) + a~_i^T u - c_i||u|| - 0.5 kappa_i||u||^2 >= 0`,
  `c_i = eps_i + kappa_i d_i`. Sparse dual solver optimizes normalized duals
  `mu_i = lambda_i c_i` with L-BFGS-B; for fixed `mu`, `u = shrink(u0 + sum_i lambda_i a~_i, C)/(1+K)`
  with `C=sum lambda_i c_i`, `K=sum lambda_i kappa_i`; it never forms a `p x p` matrix.
  Dense reference solvers: SciPy SLSQP and optional CVXPY (CLARABEL/OSQP/SCS) used in tests.
  Safety fallback returns `u=0` if a solver tolerance failure would violate retained facets.
- `learner.py`: plain-SGD proposal `u0 = -eta * grad CE`, projection over retained facets,
  apply `u*`, advance every retained `d_i += ||u*||`, compute new post-update facets,
  candidate pool = retained + new, probe projection over the pool with the current
  minibatch's post-update gradient proposal to obtain duals, select at most `K` by the
  exact lexicographic rule (positive `mu` first, larger `mu` first, then smallest
  normalized slack distance `rho_i = lower_i/(||a~_i||+eps_i+eps0)`; ties by pool index).
  Fixed-size state serialization: header 24 bytes + `K` fixed blocks of
  `6k+16` bytes (sparse) or `4p+16` bytes (dense oracle). No inputs/labels/logits/features/
  old models/loaders are stored.
- `baselines.py`: plain SGD; task-boundary diagonal EWC (`lambda=10`, per-task diagonal
  Fisher + anchor); task-boundary OGD (orthonormalized old-task gradient directions);
  SketchOGD-style fixed FD sketch of positive-margin gradients with nullspace projection;
  QGPM-style minimal quantized FD subspace reference (int8 rows + scales); AFCS
  (fixed-rank FD sketch of affine output-Jacobian rows, per-example logits observable,
  Rademacher output sketch, non-increase energy projection via Woodbury/bisection).
  All baselines' memory is matched to FAMe sparse `K=16,k=8` (1048 bytes) unless noted.

## 3. Stage 2 — deterministic tests (all pass)

`outputs/../logs/unit_tests.log`: **17/17 OK** in 18.7 s. Coverage of the handoff list:

1. margin semantics (`m>=0 => true logit >= every competitor`, scalar/batch parity);
2. dense gradient vs finite differences on a tiny MLP (`max|a-FD| < 1e-5`);
3. sparse residual identity vs final stored fp16 vector (including quantization error);
4. anchor identity `a~^T theta_i + b = m_i` (sparse and dense);
5. linear bound never exceeds exact affine margin over random displacements (`kappa=0`);
6. nonlinear Taylor bound on a tiny two-layer tanh MLP with certified analytic Hessian
   bound; bound never exceeds true margin along random paths, and analytic bound verified
   against autograd Hessian spectral norm;
7. sparse dual solver vs dense SLSQP and CVXPY (CLARABEL/OSQP/SCS installed in isolated
   `fame_deps`): feasible, objective/u agree within 2e-3 / 2e-4 on tiny problems, for
   `kappa=0` and `kappa>0`;
8. feasibility of every applied update against every retained facet (`>= -2e-5`);
9. descent and projection variational inequality `g^T u* <= -||u*||^2/eta`;
10. zero-update feasibility when retained lower bounds are non-negative;
11. dual-selection determinism (identical state bytes over repeated runs; tie-break);
12. fixed memory: exact state bytes constant at 1, 10, 100, 1000, 10000 observations
    (`K=4,k=3` -> 160 bytes); active set fills and evicts while bytes stay constant;
13. no-hidden-data audit (state dict keys only facets/config/counters; facet slots only;
    no tensors/inputs/logits/features/models/loaders in learner state);
14. numerical edges (empty pool, zero/tiny gradient, negative acquired margin not
    acquired, duplicate facets, nearly dependent normals, non-finite kappa rejected,
    infeasible numerical state returns finite result without crash).

## 4. Stage 3 — synthetic stream results

Scenarios (`tau=1.0`, plain SGD `eta=0.1` linear / `0.05` MLP; correlated class
prototypes; all `C` logits present from initialization):

- `linear_joint`: C=6,d=8, 3 class-incremental tasks, jointly linearly feasible.
- `linear_imbalanced`: task 0 has 12 small-margin samples (0.8/0.2 prototype blend),
  tasks 1–2 have 40 large-margin samples each.
- `linear_conflict`: task 1 reuses task 0's input prototypes with different labels
  (jointly infeasible).
- `mlp_joint` / `mlp_conflict`: two-layer tanh MLP d=4,h=8,C=4, 2 tasks, 28 train
  samples/task; certified κ uses the analytic global bound with `B2 = ||W2_i||_F + 2`.
- Ordering sensitivity: `linear_joint_rev`, `linear_imbalanced_rev` reverse task order.

### 4.1 Main comparison (memory-matched to FAMe sparse K=16,k=8 = 1048 bytes)

Means over available seeds (3 seeds for linear_joint/imbalanced, 2 for conflict/MLP,
1 for reversed); `avg` = average old-task accuracy, `wt` = worst-task accuracy,
`wm` = worst historical margin, `p10` = 10th-percentile margin, `ld` = lower-decile mean
margin, `ratio` = mean `||u*||/||u0||` (plasticity).

| scenario | method | avg | wt | wm | p10 | ratio | mem B |
|---|---|---:|---:|---:|---:|---:|---:|
| linear_joint | SGD | 0.903 | 0.812 | −0.59 | −0.09 | 1.000 | 0 |
| linear_joint | EWC | 0.938 | 0.854 | −0.35 | +0.14 | 1.000 | 1296 |
| linear_joint | OGD | 0.951 | 0.875 | +0.11 | +0.71 | 0.993 | 648 |
| linear_joint | SketchOGD | 0.972 | 0.938 | −0.50 | −0.11 | 0.474 | 880 |
| linear_joint | QGPM ref | 1.000 | 1.000 | −0.44 | −0.17 | 0.361 | 1002 |
| linear_joint | AFCS | 0.847 | 0.625 | −1.13 | −0.68 | 0.801 | 896 |
| linear_joint | FAMe dense (κ) | 0.389 | 0.000 | −2.76 | −2.39 | 0.221 | 3736 |
| linear_joint | FAMe sparse (κ) | 0.340 | 0.000 | −2.40 | −2.10 | 0.114 | 1048 |
| linear_joint | FAMe dense (κ=0) | 0.938 | 0.854 | −0.28 | +0.17 | 0.998 | 3736 |
| linear_joint | FAMe sparse (κ=0) | 0.611 | 0.021 | −4.92 | −4.10 | 0.484 | 1048 |
| linear_imbalanced | SGD | 0.826 | 0.562 | −1.28 | −0.24 | 1.000 | 0 |
| linear_imbalanced | EWC | 0.951 | 0.896 | −0.57 | +0.20 | 1.000 | 1296 |
| linear_imbalanced | OGD | 0.951 | 0.854 | −0.49 | +0.53 | 0.993 | 648 |
| linear_imbalanced | SketchOGD | 0.944 | 0.833 | −0.60 | −0.17 | 0.350 | 880 |
| linear_imbalanced | QGPM ref | 0.979 | 0.938 | −0.40 | −0.19 | 0.295 | 1002 |
| linear_imbalanced | AFCS | 0.715 | 0.188 | −2.14 | −0.95 | 0.790 | 896 |
| linear_imbalanced | FAMe dense (κ) | 0.368 | 0.000 | −3.04 | −2.69 | 0.135 | 3736 |
| linear_imbalanced | FAMe sparse (κ) | 0.389 | 0.000 | −2.78 | −2.50 | 0.093 | 1048 |
| linear_imbalanced | FAMe dense (κ=0) | 0.924 | 0.792 | −0.64 | −0.02 | 0.995 | 3736 |
| linear_imbalanced | FAMe sparse (κ=0) | 0.625 | 0.104 | −6.11 | −5.24 | 0.320 | 1048 |
| mlp_joint | SGD | 0.547 | 0.094 | −1.94 | −1.78 | 1.000 | 0 |
| mlp_joint | EWC | 0.625 | 0.250 | −1.75 | −1.55 | 1.000 | 1216 |
| mlp_joint | OGD | 0.688 | 0.375 | −0.91 | −0.71 | 0.962 | 608 |
| mlp_joint | SketchOGD | 0.719 | 0.438 | −0.84 | −0.66 | 0.651 | 928 |
| mlp_joint | QGPM ref | 0.672 | 0.438 | −0.58 | −0.48 | 0.604 | 976 |
| mlp_joint | AFCS | 0.531 | 0.062 | −1.69 | −1.50 | 0.746 | 940 |
| mlp_joint | FAMe dense (κ) | 0.250 | 0.000 | −2.11 | −1.89 | 0.187 | 5144 |
| mlp_joint | FAMe sparse (κ) | 0.250 | 0.000 | −2.11 | −1.89 | 0.183 | 1048 |
| mlp_joint | FAMe dense (κ=0) | 0.672 | 0.344 | −1.12 | −0.92 | 0.949 | 5144 |
| mlp_joint | FAMe sparse (κ=0) | 0.375 | 0.000 | −2.77 | −2.61 | 0.371 | 1048 |

Conflict scenarios (per-task final accuracy; task 0 is the protected old task, task 1 the
conflicting new task):

- `linear_conflict`: SGD/EWC/OGD/SketchOGD end at task0 0.0 / task1 1.0 (old task lost);
  QGPM partial trade-off (avg 0.469, worst-task 0.250); AFCS avg 0.234 (one seed preserves
  task0 0.94, one loses both); FAMe dense/sparse (κ) preserve **task0 1.0 / task1 0.0**
  (complete new-task plasticity collapse); FAMe dense (κ=0) behaves like SGD (0.0/1.0);
  FAMe sparse (κ=0) also collapses to task0 1.0 / task1 0.0 because the sparse residual
  cone blocks new-task updates.
- `mlp_conflict`: SGD/EWC/OGD/SketchOGD task0 0.0 / task1 ~1.0; QGPM partial (0.19/0.62
  on one seed); FAMe (κ) avg 0.359, task0 0.44–0.50 / task1 0–0.50; FAMe sparse (κ=0)
  avg 0.375 with task0 1.0/0.5 and task1 0.0.

### 4.2 Sparsity and active-set-size sensitivity (κ=0 and κ certified)

`linear_joint` seed 0, K=16, FAMe sparse κ=0 (`avg / wt / wm / p10 / ratio / mem`):
k=8 `0.65 / 0.00 / −4.55 / −3.82 / 0.44 / 1048B`; k=16 `0.79 / 0.38 / −2.69 / −1.74 /
0.78 / 1816B`; k=32 `1.00 / 1.00 / −0.24 / +0.50 / 0.95 / 3352B`; k=48 `0.98 / 0.94 /
−0.24 / +0.26 / 0.99 / 4888B`. `linear_imbalanced`: k=8 `0.67 / 0.00 / −6.69`;
k=16 `0.92 / 0.75 / −1.19`; k=32 `1.00 / 1.00 / +0.74`; k=48 `1.00 / 1.00 / +0.16`.
`mlp_joint`: k=8 `0.50 / 0.00`; k=16 `0.50 / 0.00`; k=32 `0.62 / 0.25 / −1.40`;
k=48 `0.75 / 0.50 / −0.32`. With certified κ, all k stay at `avg 0.33 / wt 0.00`
(linear) and `avg 0.25 / wt 0.00` (MLP): the path-length curvature term, not sparsity,
dominates the collapse.

K sweep (k=32 for linear, k=48 for MLP, κ=0): linear_joint K=4 `0.958/0.875`, K=8/16/32
`1.000/1.000`; linear_imbalanced K=4/8/16/32 `1.000/1.000`; mlp_joint K=4 `0.719/0.438`,
K=8 `0.719/0.438`, K=16/32 `0.750/0.500`. Larger K helps until saturation; K=4 on
linear_joint leaves 10 discarded-facet violations.

### 4.3 Active-set selection ablation (κ=0, K=16, k=32 linear / k=48 MLP; 2 seeds)

| scenario | selector | avg | wt | wm | p10 | discarded violations | evictions |
|---|---|---:|---:|---:|---:|---:|---:|
| linear_imbalanced | dual | 1.000 | 1.000 | +0.88 | +1.28 | 0.0 | 62 |
| linear_imbalanced | random | 0.958 | 0.875 | −0.28 | +0.60 | 2.0 | 63 |
| linear_imbalanced | recent | 0.875 | 0.625 | −0.92 | +0.24 | 3.5 | 63 |
| linear_imbalanced | smallest slack | 1.000 | 1.000 | +0.88 | +1.28 | 0.0 | 62 |
| linear_joint | dual | 1.000 | 1.000 | +0.13 | +0.77 | 0.5 | 45 |
| linear_joint | random | 1.000 | 1.000 | +0.18 | +0.89 | 0.5 | 45 |
| linear_joint | recent | 0.938 | 0.875 | −0.95 | −0.21 | 8.0 | 46 |
| linear_joint | smallest slack | 1.000 | 1.000 | +0.13 | +0.77 | 0.5 | 45 |
| mlp_joint | dual | 0.859 | 0.719 | −0.20 | −0.05 | 1.0 | 15 |
| mlp_joint | random | 0.844 | 0.688 | −0.50 | −0.27 | 3.5 | 16 |
| mlp_joint | recent | 0.844 | 0.688 | −0.72 | −0.48 | 4.5 | 16 |
| mlp_joint | smallest slack | 0.859 | 0.719 | −0.20 | −0.05 | 1.0 | 15 |

Dual-pressure beats recent-only (and random on imbalanced/MLP) but is **identical to
smallest-slack selection in every run**; these experiments do not show an effect of dual
pressure beyond slack ordering.

### 4.4 Offline audits, memory, solver, churn

- **Certified κ**: retained true-margin lower bound valid in 100% of retained facets in all
  runs; retained affine bound valid 100%; mean `true_margin − lower_bound` gap 0.03–0.63.
  All discarded-facet violations 0 because certified runs acquire few facets (mean 13–16)
  and mostly freeze; average evictions 2.6–4.0.
- **First-order-only κ=0 dense oracle**: true-margin lower bound valid 0% (expected; no
  nonlinear guarantee), affine bound valid 100%, gap negative −0.22 to −1.89; discarded
  facets with negative final true margin: linear_joint 3.3, linear_imbalanced 2.3,
  linear_conflict 7.0, mlp_joint 2.0, mlp_conflict 3.5 (mean per run).
- **Sparse κ=0 at k=8**: retained true-margin bound appears valid (residual conservatism)
  but performance is poor; discarded violations 0 because the residual cone blocks most
  updates (ratio 0.32–0.49 linear, 0.37 MLP). At k=32/48 discarded violations reappear
  (0–8 depending on scenario), and true-margin bound is no longer valid (lb valid 0% in
  dense; sparse k=48 likewise).
- **Memory**: sparse FAMe `K=16,k=8` = 1048 bytes; `k=16` = 1816; `k=32` = 3352;
  `k=48` = 4888; dense oracle = 3736 (linear p=54) / 5144 (MLP p=76). Matched baselines:
  SketchOGD 880/928, QGPM 1002/976, AFCS 896/940, OGD 648/608 (grows with tasks), EWC
  1296/1216 (grows with tasks). Transient dense gradient is `p*8` bytes (432/608 B);
  AFCS additionally needs a `C*p` transient Jacobian (2592/2432 B). The harness's offline
  source/dense-gradient audit table is external to FAMe state (reported separately in
  JSON as `harness_audit_bytes`) and never enters learner state.
- **Runtime/solver**: certified runs mean solver time 0.079 s (dense) / 0.092 s (sparse)
  per step (L-BFGS-B often runs many iterations near degenerate cones); κ=0 dense
  0.0013 s/step, κ=0 sparse 0.022 s/step. Certified runs also produced extreme normalized
  dual multipliers in the collapse regime (probe `max_mu` mean up to ~1e10–1e16 across
  runs), a numerical fragility of the dual solver on near-degenerate constraints.
- **Ordering sensitivity**: reversing task order changes results: linear_joint_rev SGD
  0.917/0.750, QGPM 1.000/1.000, FAMe sparse κ=0 0.667/0.000, FAMe dense κ=0 1.000/1.000,
  FAMe certified 0.333–0.354; linear_imbalanced_rev all baselines 1.000/1.000, FAMe sparse
  κ=0 0.667/0.000, FAMe dense κ=0 1.000/1.000, certified ~0.33–0.35.

## 5. Falsification verdict and stop conditions

Against the proposal's falsifiable predictions:

1. **Linear jointly feasible hard-margin projection preserves retained margins and
   converges to a feasible point**: only partially. Retained lower bounds are valid and
   feasibility holds; with κ=0 the model learns and mostly retains, but certified κ
   collapses updates (avg 0.33–0.39, worst-task 0) even though the stream is jointly
   feasible.
2. **Nonlinear certified Taylor bound is valid and informative over realistic path
   lengths**: validity holds (tests and offline audit 100%), but it is **not informative**
   — the quadratic path-length term quickly freezes learning (plasticity ratio 0.09–0.22;
   MLP avg 0.25).
3. **Sparse residual predicts uncertainty and larger k tightens the bound**: residual
   magnitude behaves as expected (k=8/16 collapses feasible cone; k=32/48 recovers), but
   at practical memory (k=8–16 of p=54–76) the method is worse than matched baselines.
4. **At matched memory FAMe improves worst-decile/worst-task retention over SGD,
   SketchOGD/QGPM and AFCS without collapsing plasticity**: **FAIL**. At 1048 bytes FAMe
   sparse κ=0 is far below SGD/EWC/OGD/SketchOGD/QGPM on all scenarios; dense oracle κ=0
   only matches SGD/EWC on linear joint (0.938/0.854 vs 0.903/0.812) and is below OGD
   (0.951/0.875), SketchOGD (0.972/0.938), QGPM (1.000/1.000); on imbalanced it is below
   QGPM/EWC/OGD; on MLP it is below SketchOGD. Only at much larger memory (k=32–48,
   3352–4888 B) does FAMe sparse κ=0 approach OGD/QGPM, without consistently exceeding
   them.
5. **Dual-pressure active set beats random/recent/smallest-margin**: beats recent-only
   and random on discarded violations, but is identical to smallest-slack; no evidence of
   an additional dual-pressure benefit.
6. Fixed `K` and serialized memory independence: **PASS** (constant bytes through 10,000
   observations).
7. If only mean accuracy improves while worst-decile remains poor, the hypothesis fails:
   here even mean accuracy does not robustly improve; worst-tail metrics are worse.

**Decision: stop FAMe at Stage 3; do not start CIFAR-100 / Tiny-ImageNet.** The failure
is structural in this implementation of the proposal: (i) the path-length Taylor bound
with a valid κ is too conservative for iterative optimization and freezes the model;
(ii) setting κ=0 removes the true-margin lower-bound guarantee and yields no robust
advantage over existing subspace/sketch baselines at matched memory; (iii) per-facet
sparse residual `eps_i ||u||` creates narrow feasible cones that collapse plasticity at
practical `k`; (iv) the active-set rule reduces to smallest-slack in these tests.
No coefficient tuning, extra controller, replay, or benchmark run was attempted.

## 6. Deliverables and source identity

- `research/fame_forensics/FAME_EXECUTOR_REPORT.md` (this report)
- `research/fame_forensics/stage0_audit.py`, `run_fame_synthetic.py`,
  `run_fame_sweeps.py`, `run_fame_active_set.py`
- `research/fame_forensics/outputs/`: `stage0_audit.json`, `summary_main.json`,
  `summary_aggregate.csv`, `runs/` (140 per-run JSON), `sweep_sparsity.json`,
  `sweep_K.json`, `active_set_ablation.json`, `active_set/` (24 per-run JSON)
- `research/fame_forensics/logs/`: `unit_tests.log`, `main_experiments.log`,
  `sweeps.log`, `active_set.log`, `stage0_audit.err`
- Implementation/tests: `fame/` (`__init__.py`, `margin.py`, `solver.py`, `learner.py`,
  `baselines.py`, `synthetic.py`), `tests/test_fame_margin.py`,
  `tests/test_fame_solver.py`, `tests/test_fame_learner.py`
- Server: `/data/hxz/fsccl74_h6_autoresearch/repo_fame` (HEAD `1e82b8b`),
  `fame_runs/` (logs/outputs), `fame_deps/` (isolated CVXPY reference deps).

Source identity: Executor commit
`1e82b8b462b435378cb8caecc22258448ced323b`; Brain FAMe branch
`096d872` (`brain/functional-margin-facet-memory`); manifest
`53b5e1cd738dc5ea788f30827ed9eb1d790d78e2d85c0c9d6e27267316b8e143`.
