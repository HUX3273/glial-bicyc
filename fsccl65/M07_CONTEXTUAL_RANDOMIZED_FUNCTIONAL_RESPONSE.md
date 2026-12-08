# FSCCL-65 — M07 Contextual Randomized Functional-Consequence Learning

Status: code candidate; CPU contract tests required; **no GPU authorization yet**.

## 1. Why revisit M07 rather than add another mechanism family

The FSCCL-63 replay established that M20 v2 never accepted a cross-state transfer. Its proposal learner transported actions, while its validator evaluated target-local training proxies. We should not create another relation graph or tune its thresholds.

M07 already contained the right *identification primitive*: randomized positive/negative micro-interventions with known sign propensity. Its implementation was not adequate:
- It perturbed scalar controls as well as layers; scalar interventions passed through the stateful Glia40 DoseBalancer, creating an order-dependent action transformation and potential carryover.
- It estimated effects by pooling positive and negative outcomes from a broad nearest-state window, without a state-conditional outcome model.
- It reduced acquisition and retention into a single pooled mean and had no explicit contextual response surface.
- Its seven-dimensional probing allocated too much intervention budget to scalar controls that we do not need to vary for this test.

FSCCL-65 keeps M07's causal micro-intervention concept and replaces the estimator/action subspace. It is not a new research mainline.

## 2. Mechanism hypothesis

A glial system can learn a local, state-conditioned response function from randomized neuronal update perturbations:

`E[y_{t+1} | x_t, d_t, c_t]`

where:
- `x_t` is the existing 32D pre-update state;
- `c_t` is a selected functional context formed from gradient conflict, old-prototype retention proxy, and layer conflict summaries;
- `d_t` is the *realised* layer-allocation contrast after action projection;
- `y_{t+1}` contains the observed acquisition and old-prototype retention training proxies.

The controller should then allocate layer plasticity according to the estimated marginal functional consequence in the current state, while preserving randomized sign support so the response remains identifiable.

## 3. Key design changes

### A. Correct the one-batch credit delay

The real training loop calls `act()` before the current forward pass, but `Transition61.outcome` is computed from current-batch logits/features before the current optimizer update. Therefore the current observation is evidence about the *previous* batch's applied update, not the action selected immediately before this forward pass. M07 now stores the current realised probe and credits it only when the next batch's outcome arrives. The first observation is a warm-up with no prior probe; the final action is naturally right-censored unless another observation arrives. The synthetic contract explicitly simulates this one-step delay.

### B. Remove scalar action perturbations

Only the three-dimensional zero-sum layer allocation subspace is probed. The four layer scales remain mean-one normalized. `distill_mult`, `apg_blend`, and `lr_mult` remain exactly at the frozen H6_eff center.

This avoids the scalar DoseBalancer's order-dependent mean-subtraction path and keeps the experiment focused on where the observed gradient conflict is localized.

### C. Randomized signed interventions

At each decision:
- select one of three orthogonal layer contrasts using uncertainty-weighted allocation;
- select positive/negative dose using a bounded propensity in [0.25, 0.75];
- log the selected contrast, sign, requested dose, and propensity;
- after the optimizer step, compute the realised dose from the canonical applied 7D action, not the requested action.

The sign remains randomized in both directions. The policy does not deterministically exploit its own current estimate and thereby destroy support.

### D. Contextual online consequence model

Each contrast owns a recursive least-squares model with forgetting factor 0.999. Its design vector contains a fixed functional context and the realised dose multiplied by that context. It predicts acquisition and retention proxies separately.

The action effect is evaluated at the current context. This is materially different from averaging all positive-dose samples against all negative-dose samples inside a fixed Euclidean radius.

### E. Explicit target limitation

The response target is `Transition61.outcome[:2]`: training-batch acquisition and old-prototype retention proxies. It is **not** held-out old-task accuracy, a causal test-set outcome, or a direct measure of final continual-learning performance.

Randomized assignment supports identification of the *local training-proxy response* to the realised layer dose under the recorded pre-action context. It does not by itself establish a causal effect on final A_last/Forget.

## 4. CPU falsification contracts

The new CPU tests require:
1. scalar controls remain exactly neutral;
2. layer allocations remain mean-one and bounded by the existing action schema;
3. sign propensities remain in [0.25, 0.75];
4. the learner uses the realised applied dose;
5. under a synthetic state-dependent response where the sign of the optimal dose reverses with a functional context coordinate, the online learner recovers the correct direction in both contexts;
6. all three independent layer contrasts receive sufficient observations.

Failure of these contracts blocks any GPU pilot.

## 5. Pilot design if CPU contracts pass

Do not launch a 20-mechanism search. Authorize only a narrow 10ep causal identification pilot:
- M07 revised, seeds 0/1 (the frozen 10ep selector requires exactly seeds 0/1);
- exact action-multiset SHUF for each candidate seed;
- reuse the existing official H6_eff 10ep baseline file; do not rerun or retune H6_eff;
- pass `--aggregate-root <new-run-root>` to every runner invocation so historical Stage 2 runs cannot contaminate aggregation;
- after both SHUF runs complete, explicitly rerun `aggregate61.py --stage 10ep --arm R61-M07` against that isolated root to produce the final selector verdict (candidate-side automatic aggregation occurs before SHUF is necessarily complete);
- fixed H6_eff control, seeds 0/1/2;
- no 30ep/200ep until the 10ep pilot passes.

The pilot is four runs total: M07 seeds 0/1, then their exact action-multiset SHUF controls seeds 0/1. Run the two candidate seeds in parallel; after both candidate action logs are complete, run the two paired SHUF controls in parallel.

The pilot must report:
- paired candidate-vs-SHUF and candidate-vs-H6_eff official metrics;
- per-task deltas and paired seed outcomes;
- intervention propensity, requested and realised dose, sign balance, contrast counts;
- online model calibration by context bins;
- whether estimated effects predict subsequent training-proxy changes on a temporally held-out segment;
- full identity/config hashes and exact source commit.

The existing Stage 2 selector remains unchanged. A mechanism that improves its proxy fit but fails official metrics is NO-GO.

## 6. Stop conditions

Stop without expansion if any of the following occurs:
- scalar H6_eff controls change;
- layer action dose is not actually applied or not recoverable from the canonical action log;
- sign propensity leaves [0.25, 0.75] or either sign loses support;
- context-conditioned response estimates do not recover the synthetic sign-reversal contract;
- candidate does not beat its exact action-multiset SHUF under the existing selector;
- any task violates the existing H6_eff per-task floor;
- official metrics do not show a credible gain over the fixed H6_eff baseline.

No selector threshold, H6_eff value, benchmark metric, or official baseline may be changed.

## 7. Current authorization

This commit changes only M07 implementation and CPU tests. It does not authorize GPU training. Executor involvement begins only after GitHub CPU CI passes and Brain reviews the exact resulting SHA and launch configuration.
