# R353 — A-Adapter Support-Pair Augmentation with Current-Data Old-Class Probes

**Status:** Brain-authored, docs-only experiment taskbook.  
**Parent Executor commit:** `f731d96348da83de8d185f41be120fbf5a0eb9b8` (`executor/h6-autoresearch`, R352 complete).  
**Candidate:** R353-ASP (Adversarial Support-Pair augmentation).  
**Track:** one H6-internal A-adaptation change; performance-first screening.  
**Authorization in this document:** implementation/tests and staged 10ep seed-0 screening only.  
**Not authorized:** 30ep, 200ep, candidate merge into the research mainline, parameter sweeps, or any unrelated source change.

---

## 0. Brain ruling

R352 closes the readout-mismatch hypothesis. The canonical evaluator was already the official normalized Mahalanobis path; changing `lebt_scope` changed telemetry but not the canonical prediction matrix. Do not revisit the readout, `floor_A`, `k_act`, adapter epoch count, covariance shrinkage, QMC-GC, or the R351 score-margin arms in this round.

R353 makes one new bet:

> H6's existing A map is fitted on paired features from natural examples of the *current* task, but is then applied to every stored old-class Gaussian. Add class-balanced, old-class-neighborhood paired features, generated only from current-task training images, to the same A-coordinate regression objective. This may improve the map exactly where H6 must extrapolate, without retaining old examples or adding a new classifier/loss/controller.

This is a **support change to the existing A fit**, not a new loss family, a prototype correction, a replay buffer, or an external protector.

The user-approved research order applies: establish a real canonical performance gain first; only after that should Brain authorize expensive analysis of why it worked. Stage 0 is restricted to tests needed for code correctness and trustworthy performance attribution.

## 1. Evidence and source facts

### 1.1 Current A fit and deployment path

At parent commit `f731d96348da83de8d185f41be120fbf5a0eb9b8`:

- `src/approach/bicyc_lebt.py`, inside `adapt_distributions` / `_adapt_routed`, creates the existing routed adapter `A_g = ctl.wrap(adapter, "A")`.
- Its natural adaptation pairs are obtained from the same current-task image batch:
  \[
  u_i=f^{-}(x_i)=\texttt{self.old\_model}(x_i),\qquad
  v_i=f^{+}(x_i)=\texttt{self.model}(x_i).
  \]
  The encoders are evaluated without updating their parameters in this A-fit block.
- The active A coordinate objective is
  \[
  L_{\mathrm{cur}}=\operatorname{MSE}(A_g(u_i),v_i),
  \]
  plus the already-existing `alpha * loss_ac` term when enabled.
- The wrapped A operator, including the current `P_A\) routing/mask, is the deployed operator used to transport old Gaussian state. Keep this operator intact.
- The transported old Gaussian state is then used by the existing QMC-GC path and official normalized evaluator.

Thus the A map is learned from current-task natural-image support and is applied to old-class feature support. R353 changes only the paired support available to this already-existing A regression.

### 1.2 Available current data and preprocessing

- `src/datasets/base_dataset.py` stores the current task's training image paths in `BaseDataset.images`; `__getitem__` opens those paths with PIL and transforms them.
- `src/datasets/data_loader.py::get_transforms` overrides the CIFAR-100 training transform with crop/flip/TrivialAugmentWide/ToTensor/Normalize and uses the CIFAR constants:
  - mean = `(0.5071, 0.4867, 0.4408)`
  - std = `(0.2675, 0.2565, 0.2761)`
- The test transform uses ToTensor plus the same normalization.
- For R353 probe construction, read **only** paths from the current `trn_loader.dataset`. Use a deterministic clean view (RGB PIL → ToTensor → the exact CIFAR normalization above), not a stochastic augmentation pipeline. Do not read validation/test paths or any earlier task's image.

### 1.3 R352 correction carried forward

The R352 erratum is authoritative: the previous `pgq_eval.old_vs_new_confusion` field labels were swapped. Do not use the former 0.7–0.8 values as old→new takeover evidence. The actual R352 terminal P3 old-only query accuracy is around 0.09, and changing telemetry readout did not improve it or any canonical metric.

## 2. Literature basis and transfer boundary

The only new paper used to motivate this candidate is:

- Dipam Goswami et al., **“Resurrecting Old Classes with New Data for Exemplar-Free Continual Learning,” CVPR 2024**, DOI: [10.1109/CVPR52733.2024.02695](https://doi.org/10.1109/CVPR52733.2024.02695).
- Open-access paper: https://openaccess.thecvf.com/content/CVPR2024/papers/Goswami_Resurrecting_Old_Classes_with_New_Data_for_Exemplar-Free_Continual_Learning_CVPR_2024_paper.pdf
- Official implementation: https://github.com/dipamgoswami/ADC

The paper's ADC method selects current-task images near each stored old-class prototype in the previous feature space, performs a few targeted input-gradient steps towards that prototype, and retains samples whose previous-model nearest-class-mean prediction matches the target old class. It then uses paired previous/current feature outputs on those inputs to estimate representation drift. Its CIFAR-100 experiments train from scratch and use \(\alpha=25\), three perturbation steps, and \(m=100\) closest current samples per old class. The authors explicitly note task-boundary and sufficient-current-data requirements.

**What transfers:** current-task images can be used to create temporary old-class-neighborhood probes without retaining old-task images; paired old/new encoder outputs on those probes can expose the feature transition near old class support.

**What does not transfer:** ADC directly corrects old prototypes. R353 must not copy that correction, add a separate prototype estimator, or replace H6's Gaussian transport. R353 feeds the paired probe features into the existing A regression only. This transfer to H6 is a hypothesis, not a result established by ADC.

## 3. Mathematical construction

At task boundary \(t\), let:

- \(f^{-}\) be the frozen previous-task encoder (`self.old_model`);
- \(f^{+}\) be the just-trained current encoder (`self.model`);
- \(\{\mu_c^{-}\}_{c=1}^{C_{\mathrm{old}}}\) be the stored old-class means in the coordinate system of \(f^{-}\);
- \(X_t\) be the current task's training images only;
- \(N_t=|X_t|\).

The current natural pairs are \(D_t=\{(f^{-}(x),f^{+}(x)):x\in X_t\}\).

### 3.1 Select old-class-neighborhood starting images

For every stored old class \(c\), calculate clean-view previous-model features \(z_i^{-}=f^{-}(x_i)\) for \(x_i\in X_t\). Select the \(m=32\) distinct current-task images with smallest Euclidean feature distance to \(\mu_c^{-}\):
\[
I_c=\operatorname{TopK}_{i\in X_t,\;m=32}
\left(-\|z_i^{-}-\mu_c^{-}\|_2^2\right).
\]

Selection is performed independently for every old class. The same current image may be selected for multiple old classes; this is intentional. Do not use current-task labels in selection.

### 3.2 Targeted input-space probe generation

For each \(c\) and each \(x\) selected into \(I_c\), work in raw RGB pixel coordinates \(x^{(0)}\in[0,1]^{3\times32\times32}\). Let \(N(\cdot)\) denote the exact differentiable CIFAR normalization used by the model.

For exactly three iterations \(r=0,1,2\):
\[
\ell_c(x^{(r)})=
\frac12\left\|f^{-}(N(x^{(r)}))-\mu_c^{-}\right\|_2^2,
\]
\[
g^{(r)}=\nabla_{x^{(r)}}\ell_c(x^{(r)}),
\]
\[
x^{(r+1)}=
\Pi_{[0,1]}
\left[
x^{(r)}
-\frac{25}{255}
\frac{g^{(r)}}{\|g^{(r)}\|_2+\epsilon}
\right].
\]

The gradient norm is computed **per image** across all pixel/channel dimensions. The minus sign is gradient descent towards the target prototype. The step size \(25/255\) expresses the ADC paper's 8-bit pixel step \(\alpha=25\) in \([0,1]\) coordinates. Clamp only to the valid pixel range; do not add a separate \(\ell_p\) budget or a new perturbation hyperparameter.

Freeze encoder parameters and keep both encoders in evaluation mode, but preserve the input Jacobian: use `torch.autograd.grad(loss, x)` with input gradients enabled. Do not use `torch.no_grad()` around the previous encoder during this operation. No model parameter, BatchNorm buffer, optimizer state, or D-router state may change.

### 3.3 NCM acceptance and paired features

After the third step, calculate the previous-model feature \(u=f^{-}(N(x^{(3)}))\). Retain this probe for target class \(c\) only when:
\[
\arg\min_{j\in\{1,\dots,C_{\mathrm{old}}\}}
\|u-\mu_j^{-}\|_2=c.
\]

For each retained input, calculate the paired current feature:
\[
v=f^{+}(N(x^{(3)})).
\]

The temporary A-support pool is therefore:
\[
D_t^{\mathrm{probe}}=
\{(u_{c,k},v_{c,k}) :
\text{the previous-model NCM prediction is }c\}.
\]

The NCM decision uses **only stored old-class means and the previous encoder**. Do not use test data, future-task information, current labels, or the new model's classifier to decide probe acceptance.

To prevent a few classes from dominating, include a class in the valid support set only if it has at least 8 accepted distinct probes among its 32 attempts. Sample the valid classes uniformly and sample probes within a selected class with replacement when necessary. Report valid-class coverage at every boundary, but do not impose an arbitrary coverage percentage gate. If no old class has a valid probe at a boundary, mark `PROBE_SUPPORT_EMPTY` and stop the candidate run because the candidate mechanism did not activate.

After feature pairs are materialized, discard generated pixel tensors. Keep only the temporary paired feature pool for this task's A fit; clear it after A adaptation. Never write probe images to disk or carry them to the next task.

### 3.4 One objective: existing A coordinate MSE on a wider support

Let \(C_v\) be the number of valid old classes and define the effective class-balanced support mass \(M_t=32C_v\). The natural current-task support mass is \(N_t=|X_t|\). Set:
\[
\rho_t=\frac{M_t}{N_t+M_t}.
\]

At each existing A optimizer step, form a natural current-task batch and a class-balanced probe batch. Compute:
\[
L_{\mathrm{cur}}=
\operatorname{MSE}(A_g(u_B),v_B),
\qquad
L_{\mathrm{probe}}=
\operatorname{MSE}(A_g(u_B^{\mathrm{probe}}),v_B^{\mathrm{probe}}),
\]
\[
\boxed{
L_{\mathrm{R353}}=
(1-\rho_t)L_{\mathrm{cur}}
+\rho_tL_{\mathrm{probe}}
+\alpha L_{\mathrm{AC,cur}}
}
\]

Here \(L_{\mathrm{AC,cur}}\) is exactly the existing `loss_ac` term computed on the natural current-task batch, with the frozen existing `alpha` and `beta`. Do not apply a new AC term to probes. When `alpha=0\), that term remains absent exactly as before.

This is the empirical squared-error risk on the union of (i) natural current-task pairs and (ii) an equal-per-old-class support set of 32 virtual pairs per valid old class. The mass ratio is determined only by the actual current training-set size and the number of currently stored old classes with valid probes. It is not a task-position schedule, protocol-specific constant, or tuned loss coefficient.

For reference, at a late P0 boundary with 90 old classes, \(N_t=5000\), and all classes valid, \(\rho_t=2880/(5000+2880)\approx0.365\). At a late P3 boundary with 95 old classes, \(N_t=2500\), \(\rho_t=3040/(2500+3040)\approx0.549\). Early boundaries receive proportionally less probe mass. These values follow from class counts and the same fixed \(m=32\); do not manually alter them.

## 4. Exact implementation boundary

### Allowed source change

Only the existing A adaptation path in `src/approach/bicyc_lebt.py` may consume R353 probe pairs and replace the natural-only MSE by the boxed weighted MSE. A small helper module is allowed for deterministic image loading, probe generation, class-balanced sampling, and tests.

Add one default-off switch:
- `GLIA_H6_A_SUPPORT_PROBES=off` by default;
- `on` enables R353-ASP for the candidate run.

The default-off route must preserve the old H6/QMC-GC no-margin computation, RNG stream, data-loader ordering, model states, gradients, and canonical `acc_tag` bit-for-bit.

### Frozen and forbidden

Do not change:
- backbone training, old/new encoder weights, D/distiller, `lambda_bi`, `lambda_cycle`, `lambda_pair`;
- `A_g\)'s architecture, initialization, `P_A\), `P_D\), any router basis/mask, `floor_A\), `floor_D\), `k_act\), APG, Ca gate, onset or refresh rules;
- `alpha\), `beta`, adapter optimizer, learning rate, weight decay, gradient clipping, scheduler, `range(self.nepochs // 2)`, number/order of optimizer steps;
- QMC-GC, Gaussian moment/covariance transport, shrinkage, normalized official evaluation, canonical metrics;
- R351 margin code/arms, ECAF/ECAFR/ECAF-R branches, DSP, score-margin, KL/profile/relational losses;
- dataset split, class order, image transforms used in the ordinary training loader, or any baseline.

Do not implement ADC's direct prototype-mean correction. Do not add old-image replay, a persistent probe/image cache, a separate classifier, an external controller, or a new mechanism family.

### Determinism and state isolation

- Use only current-task `trn_loader.dataset.images`; do not iterate the training DataLoader to construct probes, and do not touch its sampler/workers/RNG.
- Use deterministic clean image conversion and deterministic top-\(m\) selection (stable index tie-break). Use a dedicated local generator for any probe-pool sampling; never advance the global Python/NumPy/Torch/CUDA RNG states.
- Preserve each encoder's prior train/eval mode and each parameter's prior `requires_grad` value. No encoder parameter gradients may be accumulated.
- Probe generation must leave model parameters/buffers, optimizer/scheduler states, router state, and the natural DataLoader's next-batch order unchanged.
- Probe generation and support-pair construction occur once per boundary, before the existing A fit. Do not regenerate probes at every adapter epoch or optimizer step.
- All probe features must be finite and have the same feature dimension/dtype/device expectations as the natural A pairs.

## 5. Minimal Stage 0 implementation checks

These are correctness checks, not a new research gate or a reason for another diagnostic campaign:

1. **Default-off parity:** with the flag absent/off, the A loss, A parameter update, RNG states, and existing QMC-GC path are unchanged in a deterministic unit/integration fixture.
2. **Input-gradient correctness:** finite, nonzero per-image input gradients; exactly three updates; every pixel remains in \([0,1]\); encoder parameter gradients remain `None`.
3. **Encoder/state isolation:** old/new encoder parameters and buffers, D, router state, optimizer/scheduler state, and train/eval modes are restored/unchanged after generation.
4. **Targeting/filter correctness:** on a tiny synthetic feature fixture, top-\(m\) selection is correct and a probe is accepted iff previous-model NCM predicts its target old class.
5. **Class balancing/objective:** valid classes have equal sampling probability; \(\rho_t\) matches the formula; `L_cur`, `L_probe`, and existing `alpha * loss_ac` are combined exactly once.
6. **No RNG/data leakage:** global RNG states and next natural DataLoader batch are unchanged; only current training paths are read; no image/probe bytes enter persistent output files.
7. **Numerics/coverage:** accepted features and loss are finite; report valid-class coverage and accepted counts. A boundary with zero valid old classes fails closed; otherwise let the canonical performance screen decide whether partial support is useful.

Do not spend GPU time on a separate long smoke matrix. A short in-process fixture is sufficient before the first performance run.

## 6. Performance-first experiment sequence

### 6.1 Candidate and controls

- Candidate: `H6-RESET`, `--h6-variant QMC-GC`, `--margin-arm off`, R353 flag `on`.
- Same-source causal control: the same new source commit and resolved configuration, R353 flag `off`.
- Performance comparator: **B0-H6WEIGHT (aligned official BiCyc, `lambda_bi=2.95`)**, not paper-default `Official-B0` with `lambda_bi=5.0`.
- Reuse an existing completed B0-H6WEIGHT cell from the registry if the protocol/budget/seed, raw matrix, canonical evaluator and successful run identity are all verifiable. Do not repeat a completed baseline. If it is not verifiable, run a matched B0-H6WEIGHT cell on the same environment.
- Existing R351 QMC-GC no-margin controls are useful reference values, but create the same-source R353 flag-off control for the causal comparison.

At 10ep seed 0, the existing aligned B0-H6WEIGHT references are:
- P3: \(A_{\mathrm{last}}=7.42,\ A_{\mathrm{inc}}=20.947,\ F_{\mathrm{last}}=12.78\).
- P0: \(A_{\mathrm{last}}=17.53,\ A_{\mathrm{inc}}=30.094,\ F_{\mathrm{last}}=10.24\).

Existing R351 QMC-GC no-margin references:
- P3: \(8.35,\ 21.638,\ 13.57\).
- P0: \(19.18,\ 30.583,\ 8.93\).

These are screening references only; always recompute from raw matrices with the canonical evaluator and verify run identities.

### 6.2 Stage A — P3 first, one seed, 10ep

Run only:
1. R353-ASP ON, P3, seed 0, 10ep;
2. R353-ASP OFF, P3, seed 0, 10ep, same source commit/environment/configuration.

Reuse the completed matched B0-H6WEIGHT P3/10ep/seed0 cell if verifiable.

The candidate passes the **P3 seed-0 screening gate** only when all are true:
- canonical A_last(ASP) > A_last(B0-H6WEIGHT);
- canonical A_inc(ASP) > A_inc(B0-H6WEIGHT);
- canonical F_last(ASP) < F_last(B0-H6WEIGHT);
- **strict terminal per-task accuracy coverage:** using the last row of the raw task×task matrix, ASP must exceed paired B0-H6WEIGHT on at least 16 of 20 evaluation tasks (80%); equality does not count;
- versus same-source R353-ASP OFF, neither A_last nor A_inc regresses by more than 0.5 percentage points.

The purpose is to detect a direct P3 performance gain across the task sequence, not merely a terminal aggregate gain, telemetry shift, or lower forgetting value obtained by learning less. If any condition fails, stop R353-ASP. Do not run P0, 30ep, 200ep, an expanded diagnostic, or a parameter sweep. Preserve the negative result.

### 6.3 Stage B — P0 only if Stage A passes

Run:
1. R353-ASP ON, P0, seed 0, 10ep;
2. R353-ASP OFF, P0, seed 0, 10ep, same source commit/environment/configuration.

Reuse the completed matched B0-H6WEIGHT P0/10ep/seed0 cell if verifiable.

Require all three strict canonical wins over B0-H6WEIGHT, **strict terminal per-task accuracy coverage on at least 8 of 10 P0 evaluation tasks (80%)** using the last row of the raw task×task matrix (equality does not count), and no more than 0.5 percentage-point regression in P0 A_last or A_inc versus the same-source flag-off control. P0 must not materially sacrifice the current H6 advantage to achieve P3.

If Stage B fails, close R353-ASP. If both P3 and P0 pass, stop and return to Brain. This seed-0 result is a screening signal, not statistical evidence and not permission to skip the formal ladder.

### 6.4 No automatic promotion

Only after Brain reviews both protocol screens may 30ep seed-0/1/2 be authorized. 200ep is not authorized by this taskbook. If authorized later, follow the repository experiment promotion protocol exactly:
- 10ep → 30ep → 200ep, no skipped stage;
- seeds 0/1/2 paired with protocol/budget-matched B0-H6WEIGHT;
- at 30ep, the three-seed mean of all three canonical metrics must strictly beat B0 separately on P0 and P3;
- at 30ep, the three-seed mean terminal accuracy must strictly exceed matched B0 on at least 80% of tasks separately on P0 and P3 (P0 ≥8/10; P3 ≥16/20; equality does not count);
- the same 80% strict terminal per-task coverage and three-metric gate apply to 200ep final success;
- only a 30ep pass allows Brain to consider 200ep.

## 7. Required outputs (keep small and decision-oriented)

Write to `research/r353_a_support_probes/`:
- `R353_REPORT.md`: source identity, exact candidate flag/resolved config, stage-0 result, per-protocol canonical metrics and paired deltas, explicit PASS/STOP;
- `run_manifest.json`: source commit/tree cleanliness/source manifest, executable config, protocol/budget/seed, run directories and reused baseline identities;
- canonical raw task×task matrices and canonical evaluator output for each new run;
- compact per-boundary probe coverage/count and generation-time table (no image/probe data);
- logs and unit/integration test output.

Do not create a large diagnostic suite. The report's leading section must be the canonical performance comparison; explanations of mechanism behaviour are out of scope unless Brain later authorizes them after a performance pass.

## 8. Executor handoff

Executor may now:
1. implement the default-off R353-ASP path exactly within the boundaries above;
2. add the minimal Stage 0 tests;
3. run Stage A P3/10ep/seed0 ON and same-source OFF, reusing verified B0-H6WEIGHT;
4. run Stage B P0/10ep/seed0 ON/OFF only if Stage A passes;
5. report the raw matrices, canonical results, identities, test results, and one unambiguous STOP or RETURN-TO-BRAIN recommendation.

Executor must not start 30ep/200ep, modify any unrelated mechanism, merge candidate code, or broaden the candidate after a failed screen. The current PR is the Brain taskbook only.
