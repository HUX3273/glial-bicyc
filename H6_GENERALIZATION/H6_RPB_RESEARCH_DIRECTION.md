# H6-Generalization — H6-RPB v1 research direction

## Research objective

Keep H6 as the only base method. Build one protocol-generalized H6 that, protocol by protocol, exceeds official BiCyc on all three paper metrics: higher \(A_{last}\), higher \(A_{inc}\), and lower paper-matched \(F_{last}\). A candidate that improves only accuracy, or trades accuracy for slightly lower forgetting, is not a success.

The target set remains CIFAR-100 P0/P1/P2 T10 and P3 T20 for this validation, with later extension to the eight BiCyc dataset/task cells only after the current CIFAR validation supports it.

## Evidence leading to this candidate

H6-RAS v1 changed only the existing per-task \(L_{bi}\) multiplier. It executed correctly, but relative to official B0 it improved \(A_{last}\) and \(A_{inc}\) while worsening paper \(F_{last}\) in all four protocols. Relative to H6 it was near-neutral and slightly lower on accuracy. The P3 trajectory also showed lower late-task accuracy; simply increasing the global bidirectional-distillation budget is not the route forward.

H6-TCR is closed: its same-path P1/P2/P3 effects were effectively null. Do not revive its task-conditioned risk projector.

The actual H6 APG old-class projection is already present in the implementation. For a centered matrix of stored old-class means \(M_t\), the current code takes the top \(k_0=16\) right-singular directions \(Q_t\), and forms
\[
P_{old,t}=I-\lambda_0 Q_tQ_t^T,
\quad k_0=16,\quad \lambda_0=0.5.
\]
Thus its old-class projector removes a fixed trace budget
\[
B_0=\operatorname{tr}(I-P_{old,t})=\lambda_0 k_0=8.
\]
The existing outer mix is \(m_{old}=0.75\), so the nominal trace contribution after mixing remains \(m_{old}B_0=6\). The problem is that fixed rank 16 covers the same number of feature directions regardless of how the old/new class ratio grows from T10 to T20.

Historical R1-S5 found that simply increasing the fixed old-projection strength/rank or changing APG blend did not reliably close the forgetting gap. H6-RPB therefore does **not** raise total projection strength or repeat a static parameter grid.

## H6-RPB hypothesis

H6-RPB means **Ratio-Preserving Projection Budget**. It changes only two existing APG old-projector parameters at task boundaries: the rank \(k_t\) used by the existing SVD basis, and the per-direction strength \(\lambda_t\). The total trace budget is conserved.

For each observed task \(t\):
\[
r_t=\frac{N_{old,t}}{N_{new,t}},
\]
where the counts come from the actual live task_offset prefix plus the actual current task's incoming class count.

Use the frozen H6 reference operating point at the canonical T10 APG onset: 60 old classes / 10 new classes, hence \(r_{ref}=6\). Then:
\[
k_{req,t}=\max\left(16,\left\lfloor16\frac{r_t}{6}+0.5\right\rfloor\right),
\]
\[
k_t=\min\left(64,N_{old,t}-1,k_{req,t}\right),
\]
\[
\lambda_t=\min\left(1,\frac{16\cdot0.5}{k_t}\right)=\min\left(1,\frac{8}{k_t}\right).
\]
When the rank is feasible (all APG-active tasks in the registered CIFAR-100 P0-P3 matrix), this guarantees
\[
\lambda_t k_t=8
\]
and, because GLIA_APG_OLD_MIX=0.75 remains frozen, the nominal mixed old-projector budget remains 6.

Interpretation: as the old/new class ratio grows, H6 attenuates a wider span of the old-class between-class subspace, but attenuates each selected direction less strongly. It changes coverage breadth, not the total suppression budget. No new basis family is introduced: the code continues to take the top singular directions of the same stored old-class means.

Before the frozen APG start boundary, original H6 values \(k=16,\lambda=0.5\) remain in effect. P0/P1/P2 start APG at task 6; P3 starts at task 12. The schedule uses the observed current class count and does not assume future task boundaries.

## Frozen expected schedules

| Protocol | Active tasks | Scheduled rank \(k_t\) | Strength \(\lambda_t\) |
|---|---:|---|---|
| P0/P1/P2 T10 | 6–9 | 16, 19, 21, 24 | 0.5000, 0.4211, 0.3810, 0.3333 |
| P3 T20 | 12–19 | 32, 35, 37, 40, 43, 45, 48, 51 | 0.2500, 0.2286, 0.2162, 0.2000, 0.1860, 0.1778, 0.1667, 0.1569 |

## What remains unchanged

- Frozen H6 T10 / phase20 base config hashes and stage boundaries.
- H6 \(L_{bi}=2.95\), all task scales, LEBT routing, adapter, distiller and cycle term.
- APG blend 0.10, old-projector mix 0.75, APG online \(K\), beta, refresh, top-k and feature routing.
- The model, optimizer, batch size, loader, augmentation, classifier, evaluation and official BiCyc source.
- The 64-D feature space and the SVD basis construction from the stored old-class means.

No TCR, RAS, replay, exemplars, test-label access, extra losses, parameters, networks or controllers.

## Validation and interpretation

The first validation is a fixed 30ep/task CIFAR-100 matrix: P0/P1/P2/P3 × seeds 0/1/2. For same-build attribution, run same-commit H6 controls on all four protocols × the same seeds. Reuse the already audited official B0 controls; do not rerun B0.

For every protocol, report:
- \(A_{last}\), \(A_{inc}\), and paper-matched \(F_{last}\);
- supplementary \(F_{old}\) (F9/F19), never as a replacement for \(F_{last}\);
- per-seed and paired H6/B0 deltas;
- task-wise final accuracy and forgetting;
- actual rank, strength, basis rank and trace-budget schedule;
- source, config, data, class-order and run provenance.

A positive result is not assumed. The candidate must complete all registered runs unless an engineering failure occurs. No 200ep, autoresearch, or additional datasets are authorized by this validation.