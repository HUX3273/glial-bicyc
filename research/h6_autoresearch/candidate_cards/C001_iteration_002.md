# C001 iteration 002 — continuous H6 adapter scheduler progress

**Parent:** `7778d7a131824e01323ad5b1de24ed9e39141266` (retained foundation; the prior trial was reverted)  
**Observed failure:** The matched foundation passes all three P0 metrics, but on P3 its `F_last` is 0.23 points worse than B0 and terminal coverage is 12/20 versus the required 14/20. R358 measured similar total A-fit optimizer steps at 30ep for P0 and P3, but they are partitioned over 9 versus 19 boundaries. The preceding support-affine trial crashed in both cells before producing metrics, so it provides no evidence about that mechanism.

## Hypothesis

`_adapt_unrouted_quadrature` and `_adapt_routed` create a fresh `MultiStepLR` at every boundary, even though the A adapter is repeatedly optimized along a continuous sequence of representation transports. Each local fit therefore restarts the existing 30/60/90-epoch decay. Retaining scheduler progress while continuing to rebuild the adapter and optimizer will lower the step size only after cumulative A-fit work reaches those existing milestones. Later boundary maps should then make smaller, less variable updates, reducing accumulated old-Gaussian transport error and P3 forgetting while preserving the early fit behavior that supports A_last and A_inc.

## Mathematical update

Let `e_b` be the number of adapter-fit epochs at boundary `b`, and let `g = sum_b e_b` be cumulative completed A-fit epochs. Keep the inherited schedule unchanged:

\[
\eta(g)=\eta_0\,\gamma^{\#\{m\in\{30,60,90\}:m\le g\}},\qquad \gamma=0.1.
\]

The foundation instead restarts `g=0` for every boundary. The change persists only scheduler state, so the fit objective, adapter initialization, SGD momentum reset, gradient clipping, data, and transport remain unchanged. No task number or protocol identity is used.

## Code path and generality

`h6_adapter_schedule.capture_scheduler_state` and `restore_scheduler_state` carry `MultiStepLR` progress and active learning rate. `Appr._adapt_unrouted_quadrature` and `Appr._adapt_routed` use this continuity only when the stable `H6-AR` variant is active. The schedule advances by actual completed fit epochs for every registered protocol; there are no P0/P3 branches or task-position settings.

## Expected effect

Reduce late-boundary map movement and cumulative Gaussian drift, with the clearest expected gain in P3 `F_last` and terminal coverage. P0 should retain its positive `A_last`, `A_inc`, and `F_last` deltas. The promotion falsifier is failure to beat matched B0 on all three metrics with required terminal coverage on both protocols. A mechanistic falsifier is no reduction in P3 forgetting or loss of the early accuracy gains after the schedule reaches its inherited milestones.

## Isolating ablation

The foundation is the ablation: same H6-AR QMC-GC + C003 + native APG path, but a fresh scheduler at each adapter-fit boundary.

## Implementation and evidence

- Implementation SHA: assigned by `autoresearch.py finish`.
- Evidence: `autoresearch-lifecycle/verify/<finished-sha>/result.json` after the required 10ep P0/P3 screen.
- Verdict: pending verification.
