# Executor Task Book — PFTT Mechanism Validation

**Status:** SUPERSEDED. Do not implement or execute this task book. The AFCS branch contains the revised research proposal and current Executor handoff.  
**Branch:** `brain/pftt-functional-tangent-transport`  
**Algorithm spec:** `research/PFTT_ALGORITHM_PROPOSAL.md`

## Mission

Implement Pathwise Functional Tangent Transport (PFTT) as a standalone, generic rehearsal-free continual-learning mechanism. Establish mathematical/code correctness and a synthetic mechanism result. Do not integrate with or modify BiCyc/H6.

## Hard boundaries

- No old samples, replay buffers, old-task dataloaders, old validation examples, stored input tensors, generative replay, or task-specific memory.
- No task IDs, task-position conditionals, fixed epoch schedules, future information, or task-boundary callbacks.
- No BiCyc/H6 components: no Gaussian prototypes, Mahalanobis classifier, APG, LEBT, adapter transport, class-statistic transport, or H6 controller.
- No change to official baseline code, canonical metric code, data splits, class order, or existing results.
- Persistent PFTT memory must be fixed-rank and independent of the number of tasks/updates. Report exact bytes and parameter scaling.
- Do not launch CIFAR/TinyImageNet training before Brain explicitly approves the implementation and Gate 0 report.

## Stage 0 — Source and environment identity

1. Confirm branch and clean worktree.
2. Record base commit, current commit, source manifest, Python/PyTorch/CUDA versions and GPU.
3. Confirm the implementation is standalone and does not import any BiCyc/H6 module.
4. Add tests before any benchmark runner.

## Stage 1 — Implement the matrix-free core

Implement:

1. Centered-logit Jacobian actions for a minibatch.
2. JVP computation for \(J^-B\) and \(J^+B\).
3. VJP computation for \(J^{+\top}\Omega\).
4. Transport solve:
   \[
   V=B+A^\top(AA^\top+\lambda_{tr}I)^{-1}(C-AB),
   \quad A=\Omega^\top J^+,\quad C=\Omega^\top J^-B.
   \]
5. Independent-sketch transport residual.
6. Residual-weighted old/current frame envelope.
7. Fixed-rank Frequent Directions or an equivalent deterministic truncated-SVD compressor.
8. Projection of the **realized parameter displacement**. Do not claim Adam/momentum correctness from raw-gradient projection alone. Start with plain SGD.
9. A memory counter reporting basis, sketch, optimizer and model bytes separately.

The full Jacobian must never be materialized. Use deterministic random seeds for the output sketches in tests.

## Stage 2 — Required correctness tests

All tests must be deterministic and pass on CPU where practical:

- **Linear fixed-Jacobian identity:** if \(J^+=J^-\), transport returns \(V\approx B\) and residual is near numerical zero.
- **Known rotating-Jacobian recovery:** construct a synthetic linear operator path with a known orthogonal rotation; verify PFTT transports the frame better than the frozen-frame control.
- **Least-squares identity:** compare the matrix-free formula against a dense reference solve on a tiny system.
- **Projection invariant:** after every applied update, \(\|B^\top\Delta\theta\|_F\) is below tolerance.
- **No hidden sample storage:** state inspection confirms only tensors of the declared fixed shapes are retained.
- **Memory boundedness:** after 1, 10, 100, and 1,000 updates, persistent PFTT state bytes are identical (same model and rank).
- **Numerical safety:** finite values, orthonormal frame, PSD/symmetric Gram where applicable, stable ridge solve, empty/zero-rank cases.
- **Mutable buffers:** document and test the chosen BatchNorm/state policy; no silent running-stat changes outside the declared update path.

## Stage 3 — Synthetic mechanism benchmark

Use a controlled nonlinear network and a sequence where the historical function's Jacobian tangent frame is known or can be evaluated exactly by retaining synthetic ground-truth probe inputs in the *test harness only*. The algorithm itself must not receive those old probes after their acquisition.

Compare at identical parameter count, update budget and rank/memory:

1. naive SGD;
2. frozen-frame OGD/SketchOGD-style projection;
3. PFTT with transport disabled (identity transport);
4. PFTT with transport enabled;
5. PFTT with the old/current envelope disabled (ablation).

Report:
- old-support output drift after each update;
- principal-angle error between stored and true current historical tangent frames;
- local transport residual versus true old-support tangent error;
- current-task loss/accuracy or regression error;
- memory bytes and wall-clock/JVP/VJP counts;
- rank truncation residual.

The synthetic test harness may retain ground-truth historical inputs for measurement only. Add a code-level separation so those tensors are never passed to PFTT.

## Stage 4 — Brain review gate (STOP)

Send Brain:
- commit and source manifest;
- complete test logs;
- exact update equations as implemented;
- memory and compute accounting;
- plots/tables for synthetic tangent recovery and old-support drift;
- any deviations from the spec;
- a direct comparison against the frozen-frame baseline.

**Do not start CIFAR-100** until Brain signs off. A successful unit test alone is not permission to train.

## Stage 5 — If and only if Brain approves

Brain will issue a separate benchmark task book with the exact architecture, class order, matched baselines, seeds, budgets and acceptance metrics. The expected initial benchmark family is class-incremental CIFAR-100, including both 10-task × 10-class and 20-task × 5-class partitions. The candidate must be evaluated against no-replay methods at matched memory and compute, not only against naive SGD.

Current project budget preference, if approved: seeds 0/1/2 and 10ep → 30ep → 200ep, without skipping stages. Exact acceptance metrics and gates will be frozen in the later task book; do not infer them from this implementation-only document.

## Stop conditions

Stop and report, without attempting a workaround, if:
- matrix-free JVP/VJP implementation cannot reproduce the dense reference;
- projection is not applied to the realized parameter displacement;
- the frame loses orthonormality or the fixed-rank memory grows with task count;
- the transport solve is numerically unstable or prohibitively expensive;
- transport does not outperform the frozen-frame control in the known-rotation synthetic test;
- local residual does not track actual old-support tangent error in the synthetic test.

A negative result is useful: it falsifies the proposed transport mechanism before expensive benchmark training.
