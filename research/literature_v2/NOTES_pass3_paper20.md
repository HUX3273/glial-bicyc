# Literature lens notes — pass 3 (targeted, mapped to live decisions)

Only the passages that change a decision are recorded here. Paper facts, code facts,
inferences and new hypotheses are kept separate.

## 20 — Bio-inspired, task-free continual learning through activity regularization (Biol. Cybern. 2023)

**Paper facts**
- Task-free setting: task identity is omitted during training *and* testing; the authors
  target domain-IL and class-IL without boundaries.
- They catalogue how others avoid boundaries: Aljundi et al. (2019a) "circumvent the
  problem of task boundaries by heuristically detecting plateaus in the evolution of the
  loss, which signal the end of learning for a task".
- Activity regularization: weight updates are regularized *indirectly* by modulating
  neural activity, via a winner-take-all sparsity mechanism plus lateral recurrent
  gating (Eq. 3). Crucially, after gating they "re-scale the population activity to have
  the same overall magnitude as before applying the gating... we thus only change the
  distribution, but not the total level of activity."
- Evaluation (Sec. 4.1): comparing CL methods at a single learning rate and a fixed
  number of epochs is "problematic", because "both the LR and the number of epochs can
  be seen as indicators for how much a network learns, thus pointing to an inherent
  trade-off between learning the current task well and forgetting previous tasks." They
  therefore sweep a spectrum (fixed epochs, varying LR; fixed LR, varying per-task
  training accuracy) to cover "a wide spectrum between minimizing forgetting, and
  optimizing the current task."

**Mapped to H6**

1. *Readiness instead of index (supports C18).* Our LEBT onset is an absolute task index
   (`t >= 5`), which R88 shows creates a pay-without-benefit region whose size depends on
   K. Paper 20's precedent is to replace boundary knowledge with an observable signal
   derived from the learning process itself. Our C18 uses the weakest such signal that is
   still principled: the transport is activated when it is mathematically defined (>= 2
   old engrams). The stronger version (plateau detection on the loss) is available in our
   own logs and is the natural next escalation if C18's directional prediction fails.

2. *Redistribute, do not rescale (supports the per-direction mix, and rules out C13).*
   Paper 20 explicitly preserves total activity magnitude and changes only its
   distribution. Our C13 divided the KD term by a global scalar, which is a pure rescaling
   that leaves the relative weighting across classes untouched - R73/R74 proved numerically
   that this cannot change class-relative behaviour (ratio 36.0 -> 36.0). Paper 20's
   principle and our numerical result agree: an effective modification must change the
   *distribution* of constraint across directions/classes, not its total. That is exactly
   the per-direction mix (C19) and the class-conditional normalisation (C15).

3. *Report the frontier, not one point (changes how we report).* Paper 20 rejects
   single-budget comparison on principle. Our own data says the same thing quantitatively:
   the A_last margin at 30ep is 1.04 and at 200ep 1.43, while A_inc moves 0.91 -> 1.54, and
   the control-to-H6 segment shows 2.54 pp of forgetting bought for 2.01 pp of peak given
   up. A reviewer applying paper 20's argument would ask for exactly the exchange rate.
   Consequence: every results table in the paper must carry the paired deltas *and* the
   peak/forgetting decomposition at the same budget, and the claim must be stated as a
   position on the frontier rather than as a single-budget win.

**Inference (not a paper claim)**: because paper 20's sparsity mechanism freezes *incoming
connections of inactive neurons*, its protection is allocated by activity, i.e. by a
per-unit statistic, not by a per-task index. H6's `ca` gate is already per-mode; the global
`GLIA_APG_OLD_MIX` scalar is the only place where H6 still applies one number to all
directions. That is the narrowest remaining protocol-dependent construct in the transport.

**Not transferable**: their architecture (DFC with feedback weights, WTA sparsity,
recurrent gating) is a different family; importing it would violate the rule that only H6's
internal mathematics may be modified. Only the two principles above are used.
